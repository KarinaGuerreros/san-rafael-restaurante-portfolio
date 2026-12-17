<?php

use Illuminate\Foundation\Http\Middleware\PreventRequestForgery;
use Illuminate\Http\Request;
use Illuminate\Session\TokenMismatchException;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;

require 'vendor/autoload.php';
echo "Reverb ".Composer\InstalledVersions::getPrettyVersion("laravel/reverb").PHP_EOL;
$app = require 'bootstrap/app.php';
$app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();

$db = DB::selectOne('SELECT DATABASE() AS db, VERSION() AS version,
    (SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE()) AS tables_count');
echo "MySQL $db->version · $db->db · $db->tables_count tablas\n";
if ($db->db !== 'san_rafael_restaurante' || (int) $db->tables_count !== 20) {
    throw new RuntimeException('Se esperaba el esquema v1.1 de 20 tablas.');
}

$value = bin2hex(random_bytes(16));
if (! Hash::check($value, Hash::make($value))) {
    throw new RuntimeException('Error de hash.');
}

$request = Request::create(config('app.url').'/api/status', 'POST');
$request->setLaravelSession(app('session.store'));
$request->session()->regenerateToken();
$middleware = app(PreventRequestForgery::class);
$next = static fn () => response()->noContent();
try {
    $middleware->handle($request, $next);
    throw new RuntimeException('Se aceptó una solicitud sin token ni origen.');
} catch (TokenMismatchException) {
    $request->headers->set('X-CSRF-TOKEN', $request->session()->token());
    $middleware->handle($request, $next);
}
echo "Hash y validación CSRF correctos\n";
Illuminate\Support\Facades\Broadcast::connection('reverb')->broadcast(['infra-check'], 'infra.ok', ['ok' => true]);
