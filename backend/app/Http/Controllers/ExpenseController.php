<?php

namespace App\Http\Controllers;

use App\Services\Expenses;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

final class ExpenseController
{
    public function __construct(private Expenses $expenses) {}

    private function key(Request $request): string
    {
        $key = $request->header('Idempotency-Key');
        abort_unless(is_string($key) && preg_match('/^[a-f0-9]{32}$/D', $key), 400);
        return hex2bin($key);
    }

    public function verify(Request $request): array
    {
        return ['resultado' => DB::table('solicitudes')->where('actor_id', $request->user()->id)
            ->where('clave', $this->key($request))->where('operacion', 'like', 'gastos.%')
            ->first(['operacion', 'resultado_id'])];
    }

    public function index(): array
    {
        return $this->expenses->panel();
    }

    public function execute(Request $request, ?int $id = null): array
    {
        $action = $request->route()->getName();
        $date = 'required|date_format:Y-m-d|after_or_equal:1000-01-01';
        $payment = ['pagado_el' => $date.'|before_or_equal:'.now('America/Lima')->toDateString(),
            'medio' => 'required|string|max:40'];
        $rules = match ($action) {
            'gastos.categoria', 'gastos.renombrar' => ['nombre' => 'required|string|max:100'],
            'gastos.pagar' => $payment,
            default => [
                'categoria_id' => 'required|integer:strict|min:1',
                'tipo' => 'required|string|in:GENERAL,EXTRAORDINARIO',
                'concepto' => 'required|string|max:255',
                'importe' => ['required', 'string', 'regex:/^(0|[1-9][0-9]{0,11})\.[0-9]{2}$/D', 'not_in:0.00'],
                'fecha' => $date, 'codigo_comprobante' => 'required|string|max:64',
            ],
        };
        if ($action === 'gastos.crear') {
            $rules['estado'] = 'required|string|in:PENDIENTE,PAGADO';
            if ($request->input('estado') === 'PAGADO') {
                $rules += $payment;
            }
        }
        if ($id !== null) {
            $rules['revision'] = 'required|string|size:64';
        }
        abort_if(array_diff(array_keys($request->all()), array_keys($rules)), 422);
        return $this->expenses->execute($request, $this->key($request), $action, $id, $request->validate($rules));
    }
}
