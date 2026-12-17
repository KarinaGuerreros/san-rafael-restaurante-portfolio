<?php

namespace App\Services;

use App\Models\User;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\Auth;
use Illuminate\Support\Facades\Cache;

final class Sessions
{
    // Se invoca bajo bloqueo de la fila de usuario. Una pérdida de caché exige autenticación.
    public function start(Request $request, User $user): void
    {
        $key = "access:$user->id";
        $version = Cache::get($key);
        if (!$version || $user->cargo === 'COCINA') {
            $version = bin2hex(random_bytes(32));
        }
        abort_unless(Cache::put($key, $version, 28860), 503);
        $request->session()->invalidate();
        Auth::login($user);
        $request->session()->regenerate();
        $request->session()->put(['access' => $version, 'started' => time(), 'activity' => time()]);
    }

    public function revoke(User $user): void
    {
        abort_unless(Cache::put("access:$user->id", bin2hex(random_bytes(32)), 28860), 503);
    }

    public function valid(Request $request, ?User $user): bool
    {
        return $user && $user->activo && $this->remaining($request) > 0
            && is_string($request->session()->get('access'))
            && $request->session()->get('access') === Cache::get("access:$user->id");
    }

    private function remaining(Request $request): int
    {
        return min($request->session()->get('started', 0) + 28800,
            $request->session()->get('activity', 0) + config('session.lifetime') * 60) - time();
    }

    public function context(Request $request): array
    {
        $user = $request->user();
        return [
            'csrf' => csrf_token(),
            'usuario' => $user?->only(['id', 'nombre', 'login', 'cargo']),
            'segundos' => $user ? max(0, $this->remaining($request)) : 0,
        ];
    }

    public function end(Request $request): void
    {
        Auth::logout();
        $request->session()->invalidate();
        $request->session()->regenerateToken();
    }
}
