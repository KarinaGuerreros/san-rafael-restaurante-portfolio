<?php

namespace App\Http\Middleware;

use App\Services\Sessions;
use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

final class Access
{
    public function __construct(private Sessions $sessions) {}

    public function handle(Request $request, Closure $next, string $scope = 'session'): Response
    {
        $user = $request->user();
        if ($user && !$this->sessions->valid($request, $user)) {
            $this->sessions->end($request);
            $user = null;
        }
        abort_if(!$user && $scope !== 'public', 401);
        abort_if($scope === 'admin' && $user?->cargo !== 'ADMINISTRADOR', 403);

        return $next($request);
    }
}
