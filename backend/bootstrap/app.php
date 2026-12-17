<?php

use Illuminate\Foundation\Application;
use Illuminate\Foundation\Configuration\Exceptions;
use Illuminate\Foundation\Configuration\Middleware;
use Illuminate\Http\Request;

return Application::configure(basePath: dirname(__DIR__))
    ->withRouting(
        web: __DIR__.'/../routes/web.php',
        commands: __DIR__.'/../routes/console.php',
        health: '/up',
    )
    ->withMiddleware(function (Middleware $middleware): void {
        $middleware->web(append: [App\Http\Middleware\ApiProtection::class]);
    })
    ->withExceptions(function (Exceptions $exceptions): void {
        $exceptions->respond(function ($response, Throwable $e, Request $request) {
            if (!$request->is('api/*')) {
                return $response;
            }
            $status = $response->getStatusCode();
            $message = match ($status) {
                400 => 'La solicitud no es válida.',
                401 => $request->isMethod('POST') && $request->is('api/sesion')
                    ? 'No se pudo iniciar sesión. Revisa tus datos.' : 'Inicia sesión nuevamente.',
                403 => 'Tu cargo no permite esta operación.',
                404 => 'No se encontró el registro.',
                409 => $e->getMessage(),
                419 => 'La sesión venció. Vuelve a ingresar.',
                422 => 'Revisa los campos indicados.',
                429 => 'Demasiados intentos. Espera un minuto antes de volver a ingresar.',
                default => 'No se pudo completar la solicitud.',
            };
            $body = ['message' => $message];
            if ($e instanceof Illuminate\Validation\ValidationException) {
                $body['errors'] = $e->errors();
            }
            return response()->json($body, $status, ['Cache-Control' => 'no-store']);
        });
        $exceptions->shouldRenderJsonWhen(
            fn (Request $request) => $request->is('api/*') || $request->expectsJson(),
        );
    })->create();
