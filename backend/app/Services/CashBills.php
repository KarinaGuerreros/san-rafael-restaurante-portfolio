<?php

namespace App\Services;

use Illuminate\Support\Collection;
use Illuminate\Support\Facades\DB;

final class CashBills
{
    public function lock(int $id): object
    {
        $table = DB::table('cuentas')->where('id', $id)->value('mesa_id');
        if ($table !== null) {
            DB::table('mesas')->lockForUpdate()->find($table, ['id']);
        }
        $account = DB::table('cuentas')->lockForUpdate()->find($id, ['id', 'mesa_id', 'cerrada_en']);
        abort_unless($account, 404);
        abort_unless($account->mesa_id === $table, 409, 'La cuenta cambió.');
        return $account;
    }

    public function open(bool $lock = false): Collection
    {
        $query = DB::table('cuentas')->whereNull('cerrada_en')->orderBy('id');
        if ($lock) {
            $query->lockForUpdate();
        }
        return $this->details($query->pluck('id')->all(), $lock);
    }

    public function one(int $id, bool $lock = false): object
    {
        $bill = $this->details([$id], $lock)->first();
        abort_unless($bill, 404);
        return $bill;
    }

    // Incluso si dos consumos dan el mismo total, la revisión identifica el detalle confirmado.
    private function details(array $ids, bool $lock): Collection
    {
        if (!$ids) {
            return collect();
        }
        $bills = DB::table('cuentas as c')->join('usuarios as u', 'c.mozo_id', '=', 'u.id')
            ->leftJoin('mesas as m', 'c.mesa_id', '=', 'm.id')->whereIn('c.id', $ids)
            ->orderBy('c.id')->get(['c.id', 'c.modalidad', 'c.abierta_en', 'c.cerrada_en',
                'm.numero as mesa', 'u.nombre as mozo']);
        $orders = DB::table('pedidos')->whereIn('cuenta_id', $ids)->orderBy('id');
        if ($lock) {
            $orders->lockForUpdate();
        }
        $orders = $orders->get(['id', 'cuenta_id', 'observacion', 'estado_cocina', 'enviado_en', 'version']);
        $lines = DB::table('lineas_pedido')->whereIn('pedido_id', $orders->pluck('id'))->orderBy('id');
        if ($lock) {
            $lines->lockForUpdate();
        }
        $lines = $lines->get()->groupBy('pedido_id');
        $orders = $orders->groupBy('cuenta_id');
        foreach ($bills as $bill) {
            $bill->total = '0.00';
            $bill->borrador = false;
            $bill->preparando = false;
            $bill->pedidos = [];
            $consumption = false;
            foreach ($orders->get($bill->id, []) as $order) {
                if (!$order->enviado_en) {
                    $bill->borrador = true;
                    continue;
                }
                $order->lineas = $lines->get($order->id, []);
                $order->subtotal = '0.00';
                foreach ($order->lineas as $line) {
                    $line->importe = bcmul($line->precio_unitario, (string) $line->cantidad, 2);
                    $order->subtotal = bcadd($order->subtotal, $line->importe, 2);
                }
                if ($order->estado_cocina !== 'CANCELADO' && count($order->lineas)) {
                    $bill->total = bcadd($bill->total, $order->subtotal, 2);
                    $consumption = true;
                }
                if ($order->estado_cocina === 'EN_PREPARACION') {
                    $bill->preparando = true;
                }
                $bill->pedidos[] = $order;
            }
            $bill->cobrable = !$bill->cerrada_en && !$bill->borrador && $consumption;
            $bill->revision = hash('sha256', json_encode([$bill->id, $bill->pedidos, $bill->borrador], JSON_THROW_ON_ERROR));
        }
        return $bills;
    }
}
