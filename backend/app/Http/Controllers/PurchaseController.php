<?php

namespace App\Http\Controllers;

use App\Services\Purchases;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

final class PurchaseController
{
    private const ID = 'required|integer:strict|min:1';
    private const DATE = 'required|date_format:Y-m-d|after_or_equal:1000-01-01';
    private const QTY = ['required', 'string', 'regex:/^(0|[1-9]\d{0,10})(\.\d{1,3})?$/D'];
    private const MONEY = ['required', 'string', 'regex:/^(0|[1-9]\d{0,11})(\.\d{1,2})?$/D'];
    private const PRICE = ['required', 'string', 'regex:/^(0|[1-9]\d{0,11})(\.\d{1,4})?$/D'];

    public function __construct(private Purchases $service) {}

    private function manager(Request $request): bool
    {
        abort_unless(in_array($request->user()->cargo, ['GERENTE', 'ADMINISTRADOR'], true), 403);
        return $request->user()->cargo === 'GERENTE';
    }

    public function index(Request $request): array
    {
        $manager = $this->manager($request);
        $date = $request->validate(['fecha' => 'sometimes|'.self::DATE])['fecha'] ?? now('America/Lima')->toDateString();
        return $this->service->panel($date, $manager);
    }

    private function key(Request $request): string
    {
        $key = $request->header('Idempotency-Key');
        abort_unless(is_string($key) && preg_match('/^[a-f0-9]{32}$/D', $key), 400);
        return hex2bin($key);
    }

    public function verify(Request $request): array
    {
        $manager = $this->manager($request);
        return ['resultado' => DB::table('solicitudes')->where('clave', $this->key($request))
            ->where('actor_id', $request->user()->id)
            ->where('operacion', 'like', $manager ? 'compras.%' : 'compras.registrar')
            ->first(['operacion', 'resultado_id'])];
    }

    public function execute(Request $request): array
    {
        $action = $request->route()->getName();
        $manager = $this->manager($request);
        abort_unless($manager || $action === 'compras.registrar', 403);
        $product = ['producto_id' => self::ID, 'cantidad' => self::QTY];
        $values = ['precio_manual' => self::PRICE, 'importe_manual' => self::MONEY];
        $amounts = $manager && $request->has('total_manual');
        $lines = match ($action) {
            'compras.registrar' => $product + ($amounts ? $values : []) + ($manager ? [
                'necesidad_id' => 'sometimes|'.self::ID.'|distinct',
                'origen' => 'required_with:lineas.*.necesidad_id|string|max:64',
            ] : []),
            'compras.importes' => ['id' => self::ID.'|distinct'] + $values,
            'compras.recepciones' => [
                'linea_compra_id' => self::ID.'|distinct', 'recibida' => self::QTY, 'aceptada' => self::QTY,
                'clasificacion' => 'required|string|in:REFRIGERADO,CONGELADO,SECO',
                'observacion_faltante' => 'nullable|string|max:255', 'motivo_devolucion' => 'nullable|string|max:255',
                'vence_el' => 'nullable|date_format:Y-m-d|after_or_equal:1000-01-01',
            ],
            default => [],
        };
        $rules = match ($action) {
            'compras.necesidades' => $product + ['fecha' => self::DATE, 'id' => 'sometimes|'.self::ID,
                'anterior' => 'required_with:id|string'],
            'compras.registrar' => ['fecha' => self::DATE, 'proveedor' => 'required|string|max:160',
                'revision_duplicado' => 'sometimes|string|size:64']
                + ($amounts ? ['total_manual' => self::MONEY] : []),
            'compras.importes' => ['compra_id' => self::ID, 'total_manual' => self::MONEY],
            'compras.pagos' => ['compra_id' => self::ID, 'fecha' => self::DATE, 'importe' => self::MONEY,
                'medio' => 'required|string|in:EFECTIVO,TRANSFERENCIA'],
            'compras.recepciones' => [],
        };
        if ($lines) {
            $rules['lineas'] = 'required|array|list|min:1';
            $rules['lineas.*'] = 'required|array:'.implode(',', array_keys($lines));
            foreach ($lines as $name => $rule) {
                $rules["lineas.*.$name"] = $rule;
            }
        }
        abort_if(array_diff(array_keys($request->all()), array_keys($rules)), 422);
        $data = $request->validate($rules);
        return $this->service->execute($request, $action, $data, $this->key($request));
    }
}
