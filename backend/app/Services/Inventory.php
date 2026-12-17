<?php

namespace App\Services;

use App\Models\User;
use Carbon\CarbonImmutable;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Validation\ValidationException;

final class Inventory
{
    public function __construct(private Sessions $sessions) {}

    // La misma lectura alimenta la vista y la comprobación bajo bloqueo.
    public function stock(?int $id = null): array
    {
        $today = CarbonImmutable::today('America/Lima');
        $used = DB::table('consumos_recepcion')->selectRaw('linea_recepcion_id, SUM(cantidad) as usada')
            ->groupBy('linea_recepcion_id');
        $entries = DB::table('lineas_recepcion as l')
            ->join('lineas_compra as c', 'c.id', '=', 'l.linea_compra_id')
            ->join('recepciones as r', 'r.id', '=', 'l.recepcion_id')
            ->leftJoinSub($used, 'u', 'u.linea_recepcion_id', '=', 'l.id')
            ->when($id !== null, fn ($q) => $q->where('c.producto_id', $id))
            ->select('c.producto_id', 'l.id as entrada', 'l.vence_el', 'r.confirmada_en', 'r.id as recepcion')
            ->selectRaw('l.aceptada - COALESCE(u.usada, 0) as restante');
        $rows = DB::table('productos as p')->leftJoinSub($entries, 'e', 'e.producto_id', '=', 'p.id')
            ->when($id !== null, fn ($q) => $q->where('p.id', $id))
            ->orderBy('p.nombre')->orderBy('p.id')->orderByRaw('e.vence_el IS NULL')
            ->orderBy('e.vence_el')->orderBy('e.confirmada_en')->orderBy('e.recepcion')->orderBy('e.entrada')
            ->select('p.*', 'e.entrada', 'e.vence_el', 'e.confirmada_en', 'e.restante')
            ->selectRaw('DATEDIFF(e.vence_el, ?) as dias', [$today->toDateString()])->get();
        $products = [];
        foreach ($rows as $row) {
            $product = $products[$row->id] ??= (object) [
                'id' => $row->id, 'nombre' => $row->nombre, 'categoria' => $row->categoria,
                'unidad' => $row->unidad, 'clasificacion' => $row->clasificacion,
                'disponible' => '0.000', 'vencido' => '0.000', 'entradas' => [],
            ];
            if ($row->entrada === null || bccomp($row->restante, '0', 3) === 0) {
                continue;
            }
            abort_if(bccomp($row->restante, '0', 3) < 0, 409, 'Saldo inconsistente. Revisa la recepción.');
            $expired = $row->dias !== null && $row->dias < 0;
            $field = $expired ? 'vencido' : 'disponible';
            $product->$field = bcadd($product->$field, $row->restante, 3);
            $product->entradas[] = [
                'id' => $row->entrada, 'restante' => $row->restante, 'vence_el' => $row->vence_el,
                'fecha' => CarbonImmutable::parse($row->confirmada_en, 'UTC')->setTimezone('America/Lima')->toDateString(),
                'dias' => $row->dias, 'vencida' => $expired, 'alerta' => $row->dias !== null && $row->dias <= 7,
            ];
        }
        foreach ($products as $product) {
            $product->revision = hash('sha256', json_encode($product, JSON_THROW_ON_ERROR));
        }
        return ['fecha' => $today->toDateString(), 'productos' => array_values($products)];
    }

    public function execute(Request $request, string $action, array $data, string $key): array
    {
        ksort($data);
        $hash = hash('sha256', json_encode([$action, $data], JSON_THROW_ON_ERROR), true);
        return DB::transaction(function () use ($request, $action, $data, $key, $hash) {
            $actor = User::sharedLock()->find($request->user()->id);
            abort_unless($this->sessions->valid($request, $actor), 401);
            abort_unless($actor->cargo === 'GERENTE', 403);
            $new = DB::table('solicitudes')->insertOrIgnore([
                'clave' => $key, 'actor_id' => $actor->id, 'operacion' => $action, 'huella' => $hash,
            ]);
            $reservation = DB::table('solicitudes')->where('clave', $key);
            if (!$new) {
                $prior = $reservation->lockForUpdate()->first();
                abort_unless($prior && $prior->actor_id === $actor->id && $prior->operacion === $action &&
                    $prior->resultado_id && hash_equals($prior->huella, $hash), 409, 'Clave usada para otra operación.');
                return ['id' => $prior->resultado_id];
            }
            if ($action !== 'inventario.producto') {
                $id = $data['producto_id'];
                abort_unless(DB::table('productos')->lockForUpdate()->find($id), 404);
                // Solo las entradas, sin invertir el orden de bloqueo con Compras.
                DB::table('lineas_recepcion')->whereIn('linea_compra_id',
                    DB::table('lineas_compra')->select('id')->where('producto_id', $id))
                    ->orderBy('id')->lockForUpdate()->pluck('id');
                $stock = $this->stock($id);
                $product = $stock['productos'][0];
                abort_unless(hash_equals($product->revision, $data['revision']), 409,
                    'Cambió el producto o su saldo. Actualiza y revisa antes de confirmar.');
                unset($data['revision'], $data['producto_id']);
            }
            if ($action === 'inventario.salida') {
                abort_unless($data['fecha'] === $stock['fecha'], 409, 'Actualiza la fecha de registro en Lima.');
                $result = $this->withdraw($actor->id, $product, $data);
            } else {
                if ($data['categoria'] === 'CARNES' && $data['unidad'] !== 'KG') {
                    throw ValidationException::withMessages(['unidad' => 'Las carnes se registran en kg.']);
                }
                if (isset($product)) {
                    abort_if($data['unidad'] !== $product->unidad, 409, 'La unidad base se conserva al editar.');
                    DB::table('productos')->where('id', $id)->update($data);
                    $result = $id;
                } else {
                    $result = DB::table('productos')->insertGetId($data);
                }
            }
            $reservation->update(['resultado_id' => $result]);
            return ['id' => $result];
        }, 3);
    }

    private function withdraw(int $actor, object $product, array $data): int
    {
        $remaining = $data['cantidad'];
        if (bccomp($remaining, '0', 3) <= 0 || (!in_array($product->unidad, ['KG', 'LITRO'], true)
            && bccomp($remaining, (string) (int) $remaining, 3) !== 0)) {
            throw ValidationException::withMessages(['cantidad' => 'Usa una cantidad positiva válida para la unidad.']);
        }
        $expired = $data['tipo'] === 'VENCIDO';
        $parts = [];
        foreach ($product->entradas as $entry) {
            if ($entry['vencida'] !== $expired) {
                continue;
            }
            $take = bccomp($remaining, $entry['restante'], 3) > 0 ? $entry['restante'] : $remaining;
            $parts[] = ['linea_recepcion_id' => $entry['id'], 'cantidad' => $take];
            $remaining = bcsub($remaining, $take, 3);
            if (bccomp($remaining, '0', 3) === 0) {
                break;
            }
        }
        abort_if(bccomp($remaining, '0', 3) !== 0, 409, 'Saldo insuficiente para esta salida.');
        $id = DB::table('salidas')->insertGetId([
            'gerente_id' => $actor, 'tipo' => $data['tipo'], 'motivo' => $data['motivo'] ?? null,
        ]);
        DB::table('consumos_recepcion')->insert(array_map(fn ($part) => $part + ['salida_id' => $id], $parts));
        return $id;
    }
}
