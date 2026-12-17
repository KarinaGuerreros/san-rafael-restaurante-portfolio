<?php

namespace App\Http\Controllers;

use App\Services\Attention;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Broadcast;
use Illuminate\Support\Facades\DB;

final class AttentionController
{
    public function __construct(private Attention $service) {}

    public function subscribe(Request $request)
    {
        abort_unless($request->user()->cargo === 'COCINA', 403);
        $request->validate([
            'channel_name' => 'required|in:private-cocina',
            'socket_id' => ['required', 'string', 'regex:/^\d+\.\d+$/D'],
        ]);
        Broadcast::channel('cocina', fn ($user) => $user->cargo === 'COCINA');
        return Broadcast::auth($request);
    }

    public function room(Request $request): array
    {
        return $this->service->room($request);
    }

    public function lookup(Request $request): array
    {
        abort_unless($request->user()->cargo === 'ATENCION', 403);
        $key = $this->service->key($request);
        $row = DB::table('solicitudes')->where('clave', $key)->where('actor_id', $request->user()->id)
            ->where('operacion', 'like', 'atencion.%')->first(['operacion', 'resultado_id']);
        return ['resultado' => $row];
    }

    public function open(Request $request, int $mesa): array
    {
        abort_unless($request->user()->cargo === 'ATENCION', 403);
        abort_if($request->all(), 422);
        return $this->service->write($request, 'abrir', $mesa, []);
    }

    public function draft(Request $request, ?int $pedido = null): array
    {
        abort_if($pedido === 0, 404);
        abort_unless($request->user()->cargo === 'ATENCION', 403);
        $rules = [
            'observacion' => 'nullable|string|max:255',
            'lineas' => 'required|array|list|min:1',
            'lineas.*' => 'array:articulo_id,cantidad,revision',
            'lineas.*.articulo_id' => 'required|integer:strict|min:1|distinct',
            'lineas.*.cantidad' => 'required|integer:strict|min:1|max:4294967295',
            'lineas.*.revision' => 'required|string|size:64',
        ];
        if ($pedido) {
            $rules['version'] = 'required|integer:strict|min:1';
        } elseif ($request->has('cuenta_id')) {
            $rules['cuenta_id'] = 'required|integer:strict|min:1';
        } else {
            $rules['modalidad'] = 'required|in:RECOJO,DELIVERY';
            if ($request->input('modalidad') === 'DELIVERY') {
                $rules += [
                    'nombre_entrega' => 'required|string|max:120',
                    'telefono' => 'required|string|max:32',
                    'direccion' => 'required|string|max:255',
                ];
            }
        }
        abort_if(array_diff(array_keys($request->all()), array_keys($rules)), 422);
        $data = $request->validate($rules);
        foreach ($data['lineas'] as &$line) {
            ksort($line);
        }
        unset($line);
        return $this->service->write($request, $pedido ? 'editar' : 'crear', $pedido, $data);
    }

    public function send(Request $request, int $pedido): array
    {
        abort_unless($request->user()->cargo === 'ATENCION', 403);
        abort_if(array_diff(array_keys($request->all()), ['version']), 422);
        $data = $request->validate(['version' => 'required|integer:strict|min:1']);
        return $this->service->write($request, 'enviar', $pedido, $data);
    }
}
