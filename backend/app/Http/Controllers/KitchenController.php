<?php

namespace App\Http\Controllers;

use App\Services\Kitchen;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Broadcast;

final class KitchenController
{
    public function __construct(private Kitchen $kitchen) {}

    public function queue(Request $request): array
    {
        abort_unless($request->user()->cargo === 'COCINA', 403);
        return $this->kitchen->queue();
    }

    public function resolve(Request $request, int $pedido): array
    {
        abort_unless($request->user()->cargo === 'COCINA', 403);
        abort_if(array_diff(array_keys($request->all()), ['estado', 'version']), 422);
        $data = $request->validate([
            'estado' => 'required|string|in:LISTO,CANCELADO',
            'version' => 'required|integer:strict|min:1',
        ]);
        return $this->kitchen->resolve($request, $pedido, $data['estado'], $data['version']);
    }

    public function notices(Request $request): array
    {
        abort_unless($request->user()->cargo === 'ATENCION', 403);
        return $this->kitchen->notices($request);
    }

    public function connection(Request $request): array
    {
        abort_unless(in_array($request->user()->cargo, ['COCINA', 'ATENCION'], true), 403);
        return ['key' => config('broadcasting.connections.reverb.key')];
    }

    public function subscribe(Request $request)
    {
        $actor = $request->user();
        abort_unless($actor->cargo === 'ATENCION', 403);
        abort_unless($request->input('channel_name') === "private-atencion.$actor->id", 403);
        $request->validate(['socket_id' => ['required', 'string', 'regex:/^\d+\.\d+$/D']]);
        Broadcast::channel('atencion.{id}', fn ($user, $id) =>
            $user->cargo === 'ATENCION' && (string) $user->id === $id);
        return Broadcast::auth($request);
    }
}
