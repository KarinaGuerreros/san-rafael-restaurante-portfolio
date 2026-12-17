<?php

namespace App\Http\Controllers;

use App\Models\User;
use App\Services\Sessions;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\RateLimiter;

final class SessionController
{
    public function __construct(private Sessions $sessions) {}

    public function show(Request $request): array
    {
        return $this->sessions->context($request);
    }

    public function login(Request $request): array
    {
        abort_if($request->user(), 409, 'Cierra la sesión actual antes de ingresar.');
        $input = $request->validate(['login' => 'required|string|max:80', 'password' => 'required|string|max:72']);
        $bucket = 'login:'.$request->ip();
        abort_if(RateLimiter::tooManyAttempts($bucket, 5), 429);
        RateLimiter::hit($bucket, 60);
        $user = User::where('login', $input['login'])->first();
        abort_if(strlen($input['password']) > 72 || str_contains($input['password'], "\0"), 401);
        if (!$user) {
            Hash::make($input['password']);
            abort(401);
        }
        abort_unless(Hash::check($input['password'], $user->password) && $user->activo, 401);
        DB::transaction(function () use ($request, $user) {
            $current = User::lockForUpdate()->find($user->id);
            abort_unless($current?->activo && $current->password === $user->password
                && $current->login === $user->login && $current->cargo === $user->cargo, 401);
            $this->sessions->start($request, $current);
        });
        RateLimiter::clear($bucket);
        return $this->show($request);
    }

    public function activity(Request $request): array
    {
        $request->session()->put('activity', time());
        return $this->show($request);
    }

    public function logout(Request $request): array
    {
        $this->sessions->end($request);
        return $this->show($request);
    }
}
