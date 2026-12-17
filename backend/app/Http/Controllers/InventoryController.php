<?php

namespace App\Http\Controllers;

use App\Services\Inventory;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

final class InventoryController
{
    public function __construct(private Inventory $inventory) {}

    private function authorize(Request $request): void
    {
        abort_unless($request->user()->cargo === 'GERENTE', 403);
    }

    private function key(Request $request): string
    {
        $key = $request->header('Idempotency-Key');
        abort_unless(is_string($key) && preg_match('/^[a-f0-9]{32}$/D', $key), 400);
        return hex2bin($key);
    }

    public function index(Request $request): array
    {
        $this->authorize($request);
        return $this->inventory->stock();
    }

    public function verify(Request $request): array
    {
        $this->authorize($request);
        return ['resultado' => DB::table('solicitudes')->where('actor_id', $request->user()->id)
            ->where('clave', $this->key($request))->where('operacion', 'like', 'inventario.%')
            ->first(['operacion', 'resultado_id'])];
    }

    public function execute(Request $request, ?int $id = null): array
    {
        $this->authorize($request);
        $action = $request->route()->getName();
        $revision = ['revision' => 'required|string|size:64'];
        if ($action === 'inventario.salida') {
            $rules = $revision + [
                'producto_id' => 'required|integer:strict|min:1',
                'cantidad' => ['required', 'string', 'regex:/^(0|[1-9][0-9]{0,10})(\.[0-9]{1,3})?$/D'],
                'tipo' => 'required|string|in:ENTREGA_COCINA,VENCIDO,MALOGRADO',
                'fecha' => 'required|date_format:Y-m-d',
            ];
            if ($request->input('tipo') !== 'ENTREGA_COCINA') {
                $rules['motivo'] = 'required|string|max:255';
            }
        } else {
            $rules = [
                'nombre' => 'required|string|max:120',
                'unidad' => 'required|string|in:KG,LITRO,UNIDAD,PAQUETE,CAJA',
                'categoria' => 'required|string|in:CARNES,POLLO,PESCADOS_MARISCOS,VERDURAS,FRUTAS,BEBIDAS,ABARROTES,LIMPIEZA,OTROS',
                'clasificacion' => 'required|string|in:REFRIGERADO,CONGELADO,SECO',
            ] + ($id !== null ? $revision : []);
        }
        abort_if(array_diff(array_keys($request->all()), array_keys($rules)), 422);
        $data = $request->validate($rules);
        if ($id !== null) {
            $data['producto_id'] = $id;
        }
        return $this->inventory->execute($request, $action, $data, $this->key($request));
    }
}
