<?php

namespace App\Services;

use App\Events\OrderSent;
use App\Models\User;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Throwable;

final class Attention
{
    public function __construct(private Sessions $sessions, private Menu $menu) {}

    private function actor(Request $request): int
    {
        $actor = User::sharedLock()->find($request->user()->id);
        abort_unless($this->sessions->valid($request, $actor), 401);
        abort_unless($actor->cargo === 'ATENCION', 403);
        return $actor->id;
    }

    // Las cuentas propias quedan protegidas frente a un cierre durante la lectura.
    public function room(Request $request): array
    {
        return DB::transaction(function () use ($request) {
            $actor = $this->actor($request);
            $tables = DB::table('mesas')->orderBy('id')->sharedLock()->get(['id', 'numero']);
            $open = DB::table('cuentas')->whereNull('cerrada_en')->orderBy('id')->sharedLock()
                ->select(['id', 'mesa_id', 'mozo_id', 'modalidad', 'nombre_entrega', 'telefono', 'direccion'])
                ->selectRaw('UNIX_TIMESTAMP(abierta_en) AS inicio')->get();
            $names = DB::table('usuarios')->whereIn('id', $open->pluck('mozo_id'))->pluck('nombre', 'id');
            $occupied = $open->whereNotNull('mesa_id')->keyBy('mesa_id');
            foreach ($tables as $table) {
                $account = $occupied->get($table->id);
                $table->estado = $account ? 'OCUPADA' : 'DISPONIBLE';
                $table->mozo = $account ? $names[$account->mozo_id] : null;
                $table->inicio = $account?->inicio;
                $table->cuenta_id = $account?->mozo_id === $actor ? $account->id : null;
            }
            $own = $open->where('mozo_id', $actor)->values();
            $orders = DB::table('pedidos')->whereIn('cuenta_id', $own->pluck('id'))
                ->where('mozo_id', $actor)->orderBy('id')->get();
            $lines = DB::table('lineas_pedido')->whereIn('pedido_id', $orders->pluck('id'))
                ->orderBy('id')->get()->groupBy('pedido_id');
            foreach ($orders as $order) {
                $order->lineas = $lines->get($order->id, []);
            }
            $groups = $orders->groupBy('cuenta_id');
            foreach ($own as $account) {
                $account->pedidos = $groups->get($account->id, []);
            }
            return ['ahora' => microtime(true), 'mesas' => $tables->sortBy('numero')->values(), 'cuentas' => $own];
        }, 3);
    }

    public function key(Request $request): string
    {
        $key = $request->header('Idempotency-Key');
        abort_unless(is_string($key) && preg_match('/^[a-f0-9]{32}$/D', $key), 400);
        return hex2bin($key);
    }

    public function write(Request $request, string $action, ?int $id, array $data): array
    {
        $key = $this->key($request);
        $operation = 'atencion.'.$action;
        ksort($data);
        $hash = hash('sha256', json_encode([$operation, $id, $data], JSON_THROW_ON_ERROR), true);
        return DB::transaction(function () use ($request, $key, $hash, $operation, $action, $id, $data) {
            $actor = $this->actor($request);
            $new = DB::table('solicitudes')->insertOrIgnore([
                'clave' => $key, 'actor_id' => $actor, 'huella' => $hash, 'operacion' => $operation,
            ]);
            $reservation = DB::table('solicitudes')->where('clave', $key);
            if (!$new) {
                $previous = $reservation->lockForUpdate()->first();
                abort_unless($previous && $previous->actor_id === $actor && $previous->resultado_id
                    && hash_equals($previous->huella, $hash), 409, 'La solicitud ya se utilizó.');
                return ['id' => $previous->resultado_id];
            }

            $result = match ($action) {
                'abrir' => $this->open($actor, $id),
                'crear', 'editar', 'enviar' => $this->order($actor, $id, $data, $action),
            };
            $reservation->update(['resultado_id' => $result]);
            if ($action === 'enviar') {
                DB::afterCommit(static function () use ($result) {
                    try {
                        event(new OrderSent($result));
                    } catch (Throwable) {
                        logger()->warning('Aviso de pedido pendiente de lectura en Cocina.', ['id' => $result]);
                    }
                });
            }
            return ['id' => $result];
        }, 3);
    }

    private function open(int $actor, int $id): int
    {
        abort_unless(DB::table('mesas')->lockForUpdate()->find($id), 404);
        abort_if(DB::table('cuentas')->where('mesa_activa', $id)->exists(), 409, 'La mesa ya está ocupada.');
        return DB::table('cuentas')->insertGetId(['modalidad' => 'MESA', 'mesa_id' => $id, 'mozo_id' => $actor]);
    }

    private function account(int $actor, int $id): int
    {
        $table = DB::table('cuentas')->where('id', $id)->value('mesa_id');
        if ($table) {
            DB::table('mesas')->lockForUpdate()->find($table);
        }
        $account = DB::table('cuentas')->lockForUpdate()->find($id);
        abort_unless($account && $account->mozo_id === $actor, 403);
        abort_if($account->cerrada_en || $account->anulada_en || $table !== $account->mesa_id,
            409, 'La cuenta ya no está abierta.');
        return $id;
    }

    private function order(int $actor, ?int $id, array $data, string $action): int
    {
        if ($id !== null) {
            $parent = DB::table('pedidos')->where('id', $id)->value('cuenta_id');
            abort_unless($parent, 404);
            $account = $this->account($actor, $parent);
            $order = DB::table('pedidos')->lockForUpdate()->find($id);
            abort_unless($order && $order->cuenta_id === $account && $order->mozo_id === $actor, 403);
            abort_if($order->estado_cocina || $order->enviado_en || $order->version !== $data['version'],
                409, 'El pedido cambió o ya se envió. Revisa la cuenta.');
            $current = DB::table('lineas_pedido')->where('pedido_id', $id)->orderBy('id')->lockForUpdate()->get();
        } elseif (isset($data['cuenta_id'])) {
            $account = $this->account($actor, $data['cuenta_id']);
        } else {
            $account = DB::table('cuentas')->insertGetId(['mozo_id' => $actor] +
                array_intersect_key($data, array_flip(['modalidad', 'nombre_entrega', 'telefono', 'direccion'])));
        }

        if ($action === 'enviar') {
            abort_if($current->isEmpty(), 409, 'El pedido está vacío.');
            foreach ($current->sortBy('articulo_id') as $line) {
                $item = $this->menu->available($line->articulo_id);
                abort_unless($item['precio'] === $line->precio_unitario && $item['nombre'] === $line->nombre,
                    409, 'La carta cambió. Revisa el pedido antes de enviarlo.');
            }
            DB::table('pedidos')->where('id', $id)->update([
                'estado_cocina' => 'EN_PREPARACION', 'enviado_en' => DB::raw('CURRENT_TIMESTAMP(6)'),
                'version' => $order->version + 1,
            ]);
            return $id;
        }

        $values = ['observacion' => $data['observacion'] ?? null];
        if ($id === null) {
            $id = DB::table('pedidos')->insertGetId($values + ['cuenta_id' => $account, 'mozo_id' => $actor]);
        } else {
            DB::table('pedidos')->where('id', $id)->update($values + ['version' => $order->version + 1]);
            DB::table('lineas_pedido')->where('pedido_id', $id)->delete();
        }
        $lines = [];
        foreach (collect($data['lineas'])->sortBy('articulo_id') as $index => $line) {
            $item = $this->menu->available($line['articulo_id']);
            abort_unless(hash_equals($item['revision'], $line['revision']), 409, 'La carta cambió. Revisa el pedido.');
            $lines[$index] = ['pedido_id' => $id, 'articulo_id' => $item['id'], 'cantidad' => $line['cantidad'],
                'nombre' => $item['nombre'], 'precio_unitario' => $item['precio']];
        }
        ksort($lines);
        DB::table('lineas_pedido')->insert(array_values($lines));
        return $id;
    }
}
