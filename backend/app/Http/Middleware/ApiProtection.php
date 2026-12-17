<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Symfony\Component\HttpFoundation\Response;

final class ApiProtection
{
    public function handle(Request $request, Closure $next): Response
    {
        // También exigir token cuando Laravel acepta Sec-Fetch-Site por sí solo.
        if (!$request->isMethodSafe()) {
            abort_if($request->header('Sec-Fetch-Site', 'same-origin') !== 'same-origin'
                || ($request->hasHeader('Origin') && $request->header('Origin') !== $request->getSchemeAndHttpHost())
                || !hash_equals($request->session()->token(), (string) $request->header('X-CSRF-TOKEN')), 419);
        }
        $response = $next($request);
        $response->headers->set('Cache-Control', 'no-store, private');
        return $response;
    }
}
