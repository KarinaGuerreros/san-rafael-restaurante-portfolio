<?php

namespace App\Services;

use App\Models\User;
use Carbon\CarbonImmutable;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Validation\ValidationException;

final class Purchases
{
    public function __construct(private Sessions $sessions) {}

    public function panel(string $date, bool $manager): array
    {
        $orders = DB::table('compras')->where('fecha', $date)
            ->orWhere('estado', 'PENDIENTE_DE_PAGO')
            ->when($manager, fn ($q) => $q->orWhereExists(fn ($pending) => $pending
                ->from('lineas_compra as l')->leftJoin('lineas_recepcion as r', 'r.linea_compra_id', '=', 'l.id')
                ->whereColumn('l.compra_id', 'compras.id')->whereNull('r.id')))
            ->orderByDesc('id')->get(['id', 'fecha', 'estado', 'total_manual', 'medio', 'pagada_en']);
        $lines = DB::table('lineas_compra as l')->whereIn('l.compra_id', $orders->pluck('id'))->select('l.id', 'l.compra_id',
            'l.producto_id', 'l.cantidad', 'l.proveedor', 'l.precio_manual', 'l.importe_manual');
        if ($manager) {
            $lines->leftJoin('lineas_recepcion as r', 'r.linea_compra_id', '=', 'l.id')
                ->addSelect('l.necesidad_id', 'r.recepcion_id', 'r.recibida', 'r.aceptada', 'r.vence_el',
                    'r.observacion_faltante', 'r.motivo_devolucion')
                ->selectRaw('r.recibida-r.aceptada AS devuelta, GREATEST(l.cantidad-r.recibida,0) AS faltante');
        }
        $groups = $lines->orderBy('l.id')->get()->groupBy('compra_id');
        foreach ($orders as $order) {
            $order->lineas = $groups->get($order->id, []);
            if ($order->pagada_en) {
                $order->pagada_en = CarbonImmutable::parse($order->pagada_en, 'UTC')->setTimezone('America/Lima')->toDateString();
            }
        }
        return [
            'fecha' => $date, 'hoy' => now('America/Lima')->toDateString(), 'compras' => $orders,
            'productos' => DB::table('productos')->orderBy('nombre')->get(),
            'necesidades' => $manager ? DB::table('necesidades')->where('fecha', $date)
                ->whereNotExists(fn ($q) => $q->from('lineas_compra')->whereColumn('necesidad_id', 'necesidades.id'))
                ->orderBy('id')->get() : [],
        ];
    }

    public function execute(Request $request, string $action, array $data, string $key): array
    {
        ksort($data);
        foreach ($data['lineas'] ?? [] as $i => $line) {
            ksort($data['lineas'][$i]);
        }
        $hash = hash('sha256', json_encode([$action, $data], JSON_THROW_ON_ERROR), true);
        return DB::transaction(function () use ($request, $action, $data, $key, $hash) {
            $actor = User::sharedLock()->find($request->user()->id);
            abort_unless($this->sessions->valid($request, $actor), 401);
            abort_unless($actor->cargo === $request->user()->cargo, 403);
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
            $id = match ($action) {
                'compras.necesidades' => $this->need($actor->id, $data),
                'compras.registrar' => $this->create($actor->id, $data),
                'compras.importes', 'compras.pagos' => $this->complete($actor->id, $data),
                'compras.recepciones' => $this->receive($actor->id, $data['lineas']),
            };
            $reservation->update(['resultado_id' => $id]);
            return ['id' => $id];
        }, 3);
    }

    private function check(bool $valid, string $message): void
    {
        if (!$valid) {
            throw ValidationException::withMessages(['compra' => $message]);
        }
    }

    private function quantity(?object $product, string $value, bool $allowZero = false): void
    {
        $this->check($product !== null, 'Selecciona un producto existente.');
        $this->check($allowZero || bccomp($value, '0', 3) > 0, 'La cantidad debe ser positiva.');
        $this->check(in_array($product->unidad, ['KG', 'LITRO']) || bccomp($value, (string) (int) $value, 3) === 0,
            'Usa cantidades enteras para unidades, paquetes y cajas.');
    }

    private function need(int $actor, array $data): int
    {
        $id = $data['id'] ?? null;
        if ($id) {
            $row = DB::table('necesidades')->lockForUpdate()->find($id);
            $this->unused([$id]);
            abort_unless($row && $row->fecha === $data['fecha'] &&
                $data['anterior'] === $row->producto_id.'/'.$row->cantidad, 409, 'La lista cambió. Actualiza antes de editar.');
        }
        $this->quantity(DB::table('productos')->sharedLock()->find($data['producto_id']), $data['cantidad']);
        unset($data['id'], $data['anterior']);
        $data['gerente_id'] = $actor;
        if (!$id) {
            return DB::table('necesidades')->insertGetId($data);
        }
        DB::table('necesidades')->where('id', $id)->update($data);
        return $id;
    }

    // El llamante ya mantiene los bloqueos exclusivos de las necesidades.
    private function unused(array $ids): void
    {
        abort_if(DB::table('lineas_compra')->whereIn('necesidad_id', $ids)->exists(),
            409, 'La necesidad ya se utilizó en una compra. Actualiza la lista diaria.');
    }

    private function create(int $actor, array $data): int
    {
        $ids = array_column($data['lineas'], 'necesidad_id');
        if ($ids) {
            $needs = DB::table('necesidades')->whereIn('id', $ids)->orderBy('id')->lockForUpdate()->get()->keyBy('id');
            $this->unused($ids);
        }
        foreach ($data['lineas'] as $line) {
            if (isset($line['necesidad_id'])) {
                $need = $needs->get($line['necesidad_id']);
                abort_unless($need && $need->producto_id === $line['producto_id'] &&
                    $line['origen'] === $need->fecha.'/'.$need->cantidad,
                    409, 'La necesidad cambió. Actualiza la lista diaria y vuelve a seleccionarla.');
            } else {
                $this->check(!isset($line['origen']), 'Falta la necesidad de origen.');
            }
        }

        // Serializar altas que comparten productos antes de buscar documentos confirmados.
        $products = DB::table('productos')->whereIn('id', array_column($data['lineas'], 'producto_id'))
            ->orderBy('id')->lockForUpdate()->get()->keyBy('id');
        foreach ($data['lineas'] as $line) {
            $this->quantity($products->get($line['producto_id']), $line['cantidad']);
        }
        $this->reviewDuplicates($actor, $data);
        $id = DB::table('compras')->insertGetId([
            'fecha' => $data['fecha'], 'registrada_por' => $actor, 'total_manual' => $data['total_manual'] ?? null,
        ]);
        foreach ($data['lineas'] as $line) {
            unset($line['origen']);
            DB::table('lineas_compra')->insert($line + ['compra_id' => $id, 'proveedor' => $data['proveedor']]);
        }
        return $id;
    }

    private function signature(array $lines, ?string $supplier, bool $amounts): array
    {
        $items = [];
        foreach ($lines as $line) {
            $name = preg_replace('/\s+/u', ' ', $supplier ?? $line['proveedor']);
            $item = [mb_strtolower(trim($name)), $line['producto_id'], bcadd($line['cantidad'], '0', 3)];
            if ($amounts) {
                $item[] = bcadd($line['precio_manual'], '0', 4);
                $item[] = bcadd($line['importe_manual'], '0', 2);
            }
            $items[] = json_encode($item, JSON_THROW_ON_ERROR);
        }
        sort($items, SORT_STRING);
        return $items;
    }

    private function reviewDuplicates(int $actor, array $data): void
    {
        $rows = DB::table('compras as c')->join('lineas_compra as l', 'c.id', '=', 'l.compra_id')
            ->where('c.fecha', $data['fecha'])->orderBy('c.id')->orderBy('l.id')
            ->get(['c.total_manual', 'l.*'])->groupBy('compra_id');
        $matches = [];
        foreach ($rows as $id => $group) {
            $total = $group->first()->total_manual;
            $amounts = isset($data['total_manual']) && $total !== null;
            if ($amounts && bccomp($total, $data['total_manual'], 2) !== 0) {
                continue;
            }
            $stored = $group->map(fn ($line) => (array) $line)->all();
            if ($this->signature($stored, null, $amounts) ===
                $this->signature($data['lineas'], $data['proveedor'], $amounts)) {
                $matches[$id] = $amounts ? 'importes iguales' : 'importes incompletos';
            }
        }
        if (!$matches) {
            return;
        }
        $revision = $data['revision_duplicado'] ?? '';
        unset($data['revision_duplicado']);
        $token = hash_hmac('sha256', json_encode([$actor, $data, $matches], JSON_THROW_ON_ERROR), config('app.key'));
        if (!hash_equals($token, $revision)) {
            $references = [];
            foreach ($matches as $id => $detail) {
                $references[] = "Compra $id ($detail)";
            }
            throw ValidationException::withMessages([
                'compra' => implode(', ', $references).'. Coinciden fecha, proveedor, productos y cantidades. '
                    .'Revisa los documentos. Confirma solo si se trata de otra compra.',
                'revision_duplicado' => $token,
            ]);
        }
    }

    private function complete(int $actor, array $data): int
    {
        $id = $data['compra_id'];
        $order = DB::table('compras')->lockForUpdate()->find($id);
        abort_unless($order, 404);
        abort_if($order->estado !== 'PENDIENTE_DE_PAGO', 409, 'La compra ya está pagada.');
        $lines = DB::table('lineas_compra')->where('compra_id', $id)->orderBy('id')->lockForUpdate()->get()->keyBy('id');
        $this->check($lines->isNotEmpty() && $lines->pluck('proveedor')->uniqueStrict()->count() === 1,
            'Se requiere un único proveedor por documento.');
        if (isset($data['lineas'])) {
            abort_if($order->total_manual !== null, 409, 'Los importes ya están registrados.');
            $this->check(count($data['lineas']) === $lines->count(), 'Completa todas las líneas.');
            foreach ($data['lineas'] as $line) {
                $this->check($lines->has($line['id']), 'La línea no pertenece a esta compra.');
                DB::table('lineas_compra')->where('id', $line['id'])->update([
                    'precio_manual' => $line['precio_manual'], 'importe_manual' => $line['importe_manual'],
                ]);
            }
            $changes = ['total_manual' => $data['total_manual']];
        } else {
            $this->check($order->total_manual !== null && $lines->every(fn ($l) =>
                $l->precio_manual !== null && $l->importe_manual !== null), 'Primero registra todos los importes.');
            $this->check(bccomp($order->total_manual, $data['importe'], 2) === 0, 'El pago debe cubrir el total exacto.');
            $this->check($data['fecha'] <= now('America/Lima')->toDateString(), 'El desembolso no puede ser futuro.');
            $changes = ['estado' => 'PAGADA', 'medio' => $data['medio'], 'pagada_por' => $actor,
                'pagada_en' => CarbonImmutable::parse($data['fecha'], 'America/Lima')->utc()];
        }
        DB::table('compras')->where('id', $id)->update($changes);
        return $id;
    }

    private function receive(int $actor, array $rows): int
    {
        $ids = array_column($rows, 'linea_compra_id');
        $source = DB::table('lineas_compra')->whereIn('id', $ids);
        $orders = DB::table('compras')->whereIn('id', (clone $source)->pluck('compra_id'))
            ->orderBy('id')->lockForUpdate()->pluck('id');
        $lines = $source->whereIn('compra_id', $orders)->orderBy('id')->lockForUpdate()->get()->keyBy('id');
        $this->check($lines->count() === count($rows), 'Revisa las líneas de origen.');
        $products = DB::table('productos')->whereIn('id', $lines->pluck('producto_id'))
            ->orderBy('id')->lockForUpdate()->get()->keyBy('id');
        $closed = DB::table('lineas_recepcion')->whereIn('linea_compra_id', $ids)->orderBy('id')->lockForUpdate()->first();
        abort_if($closed, 409, 'Una línea ya fue recibida. Actualiza la lista.');

        $id = DB::table('recepciones')->insertGetId(['gerente_id' => $actor]);
        $storage = [];
        foreach ($rows as $row) {
            $line = $lines[$row['linea_compra_id']];
            $product = $products[$line->producto_id];
            $this->quantity($product, $row['recibida'], true);
            $this->quantity($product, $row['aceptada'], true);
            $returned = bccomp($row['recibida'], $row['aceptada'], 3);
            $missing = bccomp($line->cantidad, $row['recibida'], 3) > 0;
            $this->check($returned >= 0, 'La cantidad aceptada supera la recibida.');
            $this->check($missing === isset($row['observacion_faltante']), 'Anota la observación solo si hay faltante.');
            $this->check(($returned > 0) === isset($row['motivo_devolucion']), 'Indica el motivo solo si hay devolución.');
            $storage[$product->id] ??= $row['clasificacion'];
            $this->check($storage[$product->id] === $row['clasificacion'], 'Usa una clasificación por producto.');
            unset($row['clasificacion']);
            // Esta fila es la entrada al almacén. No existe otro saldo mutable.
            DB::table('lineas_recepcion')->insert($row + ['recepcion_id' => $id]);
        }
        foreach ($storage as $product => $classification) {
            DB::table('productos')->where('id', $product)->update(['clasificacion' => $classification]);
        }
        return $id;
    }
}
