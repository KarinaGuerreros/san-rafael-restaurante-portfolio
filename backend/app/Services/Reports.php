<?php

namespace App\Services;

use Carbon\CarbonImmutable as Date;
use Illuminate\Database\Query\Builder;
use Illuminate\Support\Facades\DB;

final class Reports
{
    public const TITLES = [
        'resumen' => 'Ingresos y gastos', 'ventas' => 'Ventas', 'compras' => 'Compras',
        'ingresos' => 'Ingresos', 'gastos' => 'Gastos', 'existencias' => 'Existencias',
        'vencimientos' => 'Productos próximos a vencer',
    ];
    private const ZONE = 'America/Lima';
    private Date $start;
    private Date $end;
    private array $days = [];
    private array $sections = [];

    public function __construct(private Inventory $inventory) {}

    public function build(string $type, array $filters): array
    {
        $this->days = $this->sections = [];
        $today = Date::today(self::ZONE);
        $warehouse = in_array($type, ['existencias', 'vencimientos'], true);
        $all = $warehouse && !isset($filters['desde']);
        $this->start = Date::parse($filters['desde'] ?? $today, self::ZONE);
        $this->end = Date::parse($filters['hasta'] ?? $today, self::ZONE);
        $provider = $filters['proveedor'] ?? '';
        $period = $all ? 'Todas las fechas' : $this->start->format('d/m/Y').' – '.$this->end->format('d/m/Y');
        $note = match ($type) {
            'ventas' => 'Los cobros incluyen adicionales. El detalle solo cuenta platos.',
            'compras' => 'Suma de totales manuales registrados. Los documentos sin total quedan fuera de la suma.',
            'ingresos' => 'Cobros vigentes por fecha de confirmación en Lima.',
            'gastos' => 'Por fecha del gasto y estado actual. Los pagos por fecha de desembolso se muestran en el resumen.',
            'resumen' => 'Ingresos por cobro, pagados por fecha de pago y pendientes por fecha del gasto. Compras por separado.',
            'existencias' => 'Saldo disponible actual de entradas recibidas en el intervalo. Se excluyen los vencidos.',
            'vencimientos' => 'Alertas actuales por fecha de vencimiento. Incluye vencidos por retirar.',
        };
        // Una misma instantánea para las agregaciones independientes de cada reporte.
        DB::statement('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ');
        $totals = DB::transaction(fn () => match ($type) {
            'ventas', 'ingresos' => $this->payments($type === 'ventas'),
            'compras' => $this->purchases($provider),
            'gastos' => $this->expenses(),
            'resumen' => $this->summary(),
            default => $this->warehouse($type, $all),
        });
        if (!$warehouse && $this->days) {
            $labels = array_values(array_filter(array_keys($totals), fn ($label) => str_contains($label, '(S/)') && $label !== 'Total (S/)'));
            $this->compare($filters['comparar'] ?? 'semanal', $labels);
        }
        return ['titulo' => self::TITLES[$type], 'periodo' => $period, 'proveedor' => $provider,
            'hoy' => $today->toDateString(), 'nota' => $note, 'totales' => $totals, 'secciones' => $this->sections];
    }

    private function section(string $titulo, array $columnas, array $filas, array $numeros = []): void
    {
        $this->sections[] = compact('titulo', 'columnas', 'filas', 'numeros');
    }

    private function add(string $date, string $label, string $value): void
    {
        $this->days[$date][$label] = bcadd($this->days[$date][$label] ?? '0', $value, 2);
    }

    private function totals(array $labels): array
    {
        $totals = array_fill_keys($labels, '0.00');
        foreach ($this->days as $day) {
            foreach ($day as $key => $value) {
                $totals[$key] = bcadd($totals[$key], $value, 2);
            }
        }
        return $totals;
    }

    private function compare(string $interval, array $labels): void
    {
        $monthly = $interval === 'mensual';
        $rows = [];
        ksort($this->days);
        foreach ($this->days as $day => $values) {
            $date = Date::parse($day, self::ZONE);
            $first = $monthly ? $date->startOfMonth() : $date->startOfWeek(Date::MONDAY);
            $last = ($monthly ? $date->endOfMonth() : $date->endOfWeek(Date::SUNDAY))->startOfDay();
            $partial = $first < $this->start || $last > $this->end || $last > Date::today(self::ZONE);
            $key = max($first, $this->start)->format('d/m/Y').' – '.min($last, $this->end)->format('d/m/Y')
                .($partial ? ' · parcial' : '');
            $rows[$key] ??= [$key, ...array_fill(0, count($labels), '0.00')];
            foreach ($labels as $i => $label) {
                $rows[$key][$i+1] = bcadd($rows[$key][$i+1], $values[$label] ?? '0', 2);
            }
        }
        $this->section('Comparación '.$interval, ['Período', ...$labels], array_values($rows), range(1, count($labels)));
    }

    private function charges(): Builder
    {
        return DB::table('cobros as c')->join('cuentas as a', 'a.id', '=', 'c.cuenta_id')
            ->whereNull('c.anulado_en')->whereNull('a.anulada_en')
            ->where('c.cobrado_en', '>=', $this->start->utc())
            ->where('c.cobrado_en', '<', $this->end->addDay()->utc());
    }

    private function payments(bool $sales): array
    {
        $rows = [];
        $label = $sales ? 'Total vendido (S/)' : 'Ingresos (S/)';
        foreach ($this->charges()->orderBy('c.cobrado_en')->orderBy('c.id')->get(['c.id','c.cuenta_id','c.cobrado_en','c.importe']) as $row) {
            $local = Date::parse($row->cobrado_en, 'UTC')->setTimezone(self::ZONE);
            $this->add($local->toDateString(), $label, $row->importe);
            if (!$sales) {
                $rows[] = [$row->id, $row->cuenta_id, $local->format('d/m/Y H:i:s'), $row->importe];
            }
        }
        if (!$sales) {
            $this->section('Cobros confirmados', ['Cobro','Cuenta','Fecha en Lima','Importe (S/)'], $rows, [3]);
            return $this->totals([$label]);
        }
        $orders = $this->charges()->join('pedidos as p', 'p.cuenta_id', '=', 'c.cuenta_id')
            ->whereNotNull('p.enviado_en')->where('p.estado_cocina', '<>', 'CANCELADO');
        $count = (clone $orders)->count('p.id');
        $dishes = $orders->join('lineas_pedido as l', 'l.pedido_id', '=', 'p.id')
            ->join('articulos as t', 't.id', '=', 'l.articulo_id')->where('t.tipo', 'PLATO')
            ->groupBy('l.articulo_id', 'l.nombre')->orderByDesc('unidades')->orderBy('l.nombre')->orderBy('l.articulo_id')
            ->selectRaw('l.nombre, SUM(l.cantidad) unidades, SUM(l.cantidad * l.precio_unitario) importe')->get();
        foreach ($dishes as $dish) {
            $rows[] = [$dish->nombre, $dish->unidades, $dish->importe];
        }
        $this->section('Detalle por plato', ['Plato','Cantidad','Venta de platos (S/)'], $rows, [1,2]);
        return $this->totals([$label]) + ['Platos vendidos' => $dishes->sum('unidades'), 'Pedidos atendidos' => $count];
    }

    private function purchases(string $provider): array
    {
        $docs = $lines = [];
        $missing = 0;
        $query = DB::table('compras as c')->join('lineas_compra as l', 'l.compra_id', '=', 'c.id')
            ->join('productos as p', 'p.id', '=', 'l.producto_id')
            ->whereBetween('c.fecha', [$this->start->toDateString(), $this->end->toDateString()])
            ->when($provider !== '', fn ($q) => $q->whereRaw('LOCATE(?, l.proveedor) > 0', [$provider]))
            ->orderBy('c.fecha')->orderBy('c.id')->orderBy('l.id')
            ->select('c.id','c.fecha','c.total_manual','c.estado','l.proveedor','l.cantidad','l.precio_manual',
                'l.importe_manual','p.unidad','p.nombre');
        foreach ($query->cursor() as $row) {
            if (!isset($docs[$row->id])) {
                $docs[$row->id] = [$row->id, $row->fecha, $row->proveedor, $row->estado === 'PAGADA' ? 'Pagada' : 'Pendiente de pago',
                    $row->total_manual ?? 'Sin registrar'];
                if ($row->total_manual === null) {
                    $missing++;
                } else {
                    $this->add($row->fecha, 'Compras (S/)', $row->total_manual);
                }
            }
            $lines[] = [$row->id, $row->nombre, $row->cantidad, $row->unidad,
                $row->precio_manual ?? 'Sin registrar', $row->importe_manual ?? 'Sin registrar'];
        }
        $this->section('Documentos', ['Compra','Fecha','Proveedor','Estado','Total manual (S/)'], array_values($docs), [4]);
        $this->section('Productos', ['Compra','Producto','Cantidad','Unidad','Precio (S/)','Importe (S/)'], $lines, [2,4,5]);
        return $this->totals(['Compras (S/)']) + ['Documentos' => count($docs), 'Sin total' => $missing];
    }

    private function expenses(): array
    {
        $rows = [];
        $types = ['GENERAL' => 'General', 'EXTRAORDINARIO' => 'Extraordinario', 'MENOR_CAJA' => 'Menor de caja'];
        $query = DB::table('gastos as g')->join('categorias_gasto as k', 'k.id', '=', 'g.categoria_id')
            ->whereBetween('g.fecha', [$this->start->toDateString(), $this->end->toDateString()])
            ->orderBy('g.fecha')->orderBy('g.id')->select('g.*','k.nombre');
        foreach ($query->cursor() as $row) {
            $paid = $row->estado === 'PAGADO';
            $this->add($row->fecha, $paid ? 'Pagados (S/)' : 'Pendientes (S/)', $row->importe);
            $rows[] = [$row->fecha, $types[$row->tipo], $row->nombre, $row->concepto, $row->codigo_comprobante,
                $row->importe, $paid ? 'Pagado' : 'Pendiente', $row->pagado_el ?? '—', $row->medio ?? '—'];
        }
        $this->section('Gastos del período', ['Fecha','Tipo','Categoría','Concepto','Código','Importe (S/)','Estado','Pagado el','Medio'], $rows, [5]);
        $totals = $this->totals(['Pagados (S/)', 'Pendientes (S/)']);
        return $totals + ['Total (S/)' => bcadd($totals['Pagados (S/)'], $totals['Pendientes (S/)'], 2)];
    }

    private function summary(): array
    {
        foreach ($this->charges()->select('c.cobrado_en','c.importe')->cursor() as $row) {
            $this->add(Date::parse($row->cobrado_en, 'UTC')->setTimezone(self::ZONE)->toDateString(), 'Ingresos (S/)', $row->importe);
        }
        foreach (['PAGADO' => 'pagado_el', 'PENDIENTE' => 'fecha'] as $state => $column) {
            $expenses = DB::table('gastos')->where('estado', $state)
                ->whereBetween($column, [$this->start->toDateString(), $this->end->toDateString()])
                ->groupBy($column)->selectRaw("$column dia, SUM(importe) importe")->get();
            foreach ($expenses as $row) {
                $this->add($row->dia, $state === 'PAGADO' ? 'Pagados (S/)' : 'Pendientes (S/)', $row->importe);
            }
        }
        return $this->totals(['Ingresos (S/)', 'Pagados (S/)', 'Pendientes (S/)']);
    }

    private function warehouse(string $type, bool $all): array
    {
        $stock = $this->inventory->stock();
        $balance = $type === 'existencias';
        $rows = [];
        foreach ($stock['productos'] as $p) {
            $groups = [];
            foreach ($p->entradas as $e) {
                if ($balance ? $e['vencida'] : !$e['alerta']) {
                    continue;
                }
                $day = $balance ? $e['fecha'] : $e['vence_el'];
                if (!$all && ($day < $this->start->toDateString() || $day > $this->end->toDateString())) {
                    continue;
                }
                $key = $balance ? 'saldo' : $day;
                $groups[$key] ??= ['0.000', $e['dias']];
                $groups[$key][0] = bcadd($groups[$key][0], $e['restante'], 3);
            }
            if ($balance && $all) {
                $groups['saldo'] = [$p->disponible, null];
            }
            foreach ($groups as $day => [$qty, $days]) {
                $row = [$p->nombre, $qty, $p->unidad, $p->clasificacion];
                if (!$balance) {
                    $row = [...$row, $day, $days, $days < 0 ? 'Vencido · No disponible' : ($days === 0 ? 'Vence hoy' : 'Próximo a vencer')];
                }
                $rows[] = $row;
            }
        }
        $columns = ['Producto', $balance ? 'Disponible' : 'Remanente', 'Unidad', 'Almacenamiento'];
        if (!$balance) {
            usort($rows, fn ($a, $b) => $a[4] <=> $b[4]);
            $columns = [...$columns, 'Vence', 'Días restantes', 'Estado'];
        }
        $this->section('Almacén al '.$stock['fecha'], $columns, $rows, $balance ? [1] : [1,5]);
        return [];
    }
}
