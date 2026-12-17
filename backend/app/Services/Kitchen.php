<?php

namespace App\Services;

use App\Events\OrderResolved;
use App\Models\User;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Throwable;

final class Kitchen
{
    public function __construct(private Sessions $sessions) {}

    public function queue(): array
    {
        $orders = DB::table('pedidos as p')
            ->join('cuentas as c', 'c.id', '=', 'p.cuenta_id')
            ->leftJoin('mesas as m', 'm.id', '=', 'c.mesa_id')
            ->where('p.estado_cocina', 'EN_PREPARACION')->whereNotNull('p.enviado_en')
            ->orderBy('p.enviado_en')->orderBy('p.id')
            ->get(['p.id', 'p.version', 'p.observacion', 'c.modalidad', 'm.numero as mesa',
                DB::raw('UNIX_TIMESTAMP(p.enviado_en) AS inicio')]);
        // Tras el envío las líneas son inmutables. Solo el tipo procede de la carta actual.
        $lines = DB::table('lineas_pedido as l')
            ->join('articulos as a', 'a.id', '=', 'l.articulo_id')
            ->whereIn('l.pedido_id', $orders->pluck('id'))->orderBy('l.id')
            ->get(['l.pedido_id', 'l.nombre', 'l.cantidad', 'a.tipo'])->groupBy('pedido_id');
        foreach ($orders as $order) {
            $order->lineas = $lines->get($order->id, []);
        }
        return ['pedidos' => $orders, 'ahora' => microtime(true)];
    }

    public function notices(Request $request): array
    {
        // Incluir el resultado del autor después del cierre sin exponer la cuenta cerrada.
        $orders = DB::table('pedidos as p')
            ->join('cuentas as c', 'c.id', '=', 'p.cuenta_id')
            ->leftJoin('mesas as m', 'm.id', '=', 'c.mesa_id')
            ->where('p.mozo_id', $request->user()->id)
            ->where('p.finalizado_en', '>=', gmdate('Y-m-d H:i:s', $request->session()->get('started')))
            ->whereIn('p.estado_cocina', ['LISTO', 'CANCELADO'])
            ->orderBy('p.finalizado_en')->orderBy('p.id')
            ->get(['p.id', 'p.estado_cocina', 'p.finalizado_en', 'c.modalidad', 'm.numero as mesa']);
        return ['avisos' => $orders];
    }

    public function resolve(Request $request, int $id, string $state, int $version): array
    {
        $key = $request->header('Idempotency-Key');
        abort_unless(is_string($key) && preg_match('/^[a-f0-9]{32}$/D', $key), 400);
        $key = hex2bin($key);
        $hash = hash('sha256', "cocina.resolver:$id:$state:$version", true);

        return DB::transaction(function () use ($request, $id, $state, $version, $key, $hash) {
            $actor = User::sharedLock()->find($request->user()->id);
            abort_unless($this->sessions->valid($request, $actor), 401);
            abort_unless($actor->cargo === 'COCINA', 403);
            $inserted = DB::table('solicitudes')->insertOrIgnore([
                'clave' => $key, 'actor_id' => $actor->id, 'operacion' => 'cocina.resolver', 'huella' => $hash,
            ]);
            $reservation = DB::table('solicitudes')->where('clave', $key);
            if (!$inserted) {
                $prior = $reservation->lockForUpdate()->first();
                abort_unless($prior && $prior->actor_id === $actor->id && $prior->resultado_id === $id
                    && hash_equals($prior->huella, $hash), 409, 'Esta solicitud ya se utilizó.');
                return $this->result($id);
            }

            $parent = DB::table('pedidos')->where('id', $id)->whereNotNull('enviado_en')->value('cuenta_id');
            abort_unless($parent, 404);
            $account = DB::table('cuentas')->lockForUpdate()->find($parent);
            $order = DB::table('pedidos')->lockForUpdate()->find($id);
            abort_unless($account && $order && $order->cuenta_id === $account->id && $order->enviado_en, 404);
            abort_unless($order->estado_cocina === 'EN_PREPARACION' && $order->version === $version,
                409, 'El pedido cambió o ya se resolvió. Se actualizará la cola.');
            abort_if($state === 'CANCELADO' && $account->cerrada_en, 409,
                'No se puede cancelar un pedido de una cuenta cerrada.');

            DB::table('pedidos')->where('id', $id)->update([
                'estado_cocina' => $state, 'version' => $version + 1,
                'finalizado_en' => DB::raw('CURRENT_TIMESTAMP(6)'),
            ]);
            $reservation->update(['resultado_id' => $id]);
            DB::afterCommit(static function () use ($id, $order) {
                try {
                    event(new OrderResolved($id, $order->mozo_id));
                } catch (Throwable) {
                    logger()->warning('No se pudo difundir el cambio de Cocina.', ['pedido_id' => $id]);
                }
            });
            return $this->result($id);
        }, 3);
    }

    private function result(int $id): array
    {
        return (array) DB::table('pedidos')->where('id', $id)->first([
            'id', 'estado_cocina', 'enviado_en', 'finalizado_en',
            DB::raw('TIMESTAMPDIFF(SECOND, enviado_en, finalizado_en) AS segundos'),
        ]);
    }
}
