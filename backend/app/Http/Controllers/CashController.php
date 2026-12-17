<?php

namespace App\Http\Controllers;

use App\Services\CashRegister;
use Illuminate\Http\Request;

final class CashController
{
    private const MONEY = ['required', 'string', 'regex:/^(0|[1-9][0-9]{0,11})\.[0-9]{2}$/D'];
    private const ID = 'required|integer:strict|min:1';

    public function __construct(private CashRegister $register) {}

    private function role(Request $request): string
    {
        $role = $request->user()->cargo;
        abort_unless(in_array($role, ['CAJERO', 'GERENTE'], true), 403);
        return $role;
    }

    public function index(Request $request): array
    {
        $this->role($request);
        return $this->register->panel($request->user());
    }

    public function payment(Request $request, int $id): array
    {
        abort_unless($this->role($request) === 'GERENTE', 403);
        return $this->register->payment($id);
    }

    public function verify(Request $request): array
    {
        return $this->register->verify($request, $this->role($request));
    }

    public function execute(Request $request): array
    {
        $action = $request->route()->getName();
        $role = $this->role($request);
        abort_unless($role === CashRegister::ROLES[$action], 403);
        $shift = ['turno_id' => self::ID];
        $account = ['cuenta_id' => self::ID];
        $reason = ['motivo' => 'required|string|max:255'];
        $revision = ['revision' => 'required|string|size:64'];
        $rules = match ($action) {
            'caja.abrir' => ['numero' => 'required|integer:strict|in:1,2', 'dinero_inicial' => self::MONEY],
            'caja.cerrar' => $shift,
            'caja.cobrar' => $shift + $account + $revision + [
                'importe' => self::MONEY, 'medio' => 'required|string|in:EFECTIVO,YAPE,PLIN,TARJETA',
            ],
            'caja.comprobante' => $shift + $account + [
                'tipo' => 'required|string|in:BOLETA,FACTURA', 'numero' => 'nullable|string|max:64',
            ] + ($request->input('tipo') === 'FACTURA' ? [
                'ruc' => ['required', 'string', 'regex:/^[0-9]{11}$/D'],
                'razon_social' => 'required|string|max:255',
            ] : []),
            'caja.anularCuenta' => $account + $revision + $reason,
            'caja.anularCobro' => ['cobro_id' => self::ID] + $reason,
            'caja.gasto' => $shift + [
                'concepto' => 'required|string|max:255', 'importe' => self::MONEY,
                'fecha' => 'required|date_format:Y-m-d', 'categoria' => 'required|string|max:100',
                'codigo_comprobante' => 'required|string|max:64',
            ],
        };
        abort_if(array_diff(array_keys($request->all()), array_keys($rules)), 422);
        $data = $request->validate($rules);
        return $this->register->execute($request, $action, $data);
    }
}
