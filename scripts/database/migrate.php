<?php

use Illuminate\Contracts\Console\Kernel;
use Illuminate\Support\Facades\DB;

require 'vendor/autoload.php';
$app = require 'bootstrap/app.php';
$app->make(Kernel::class)->bootstrap();

// Solo el proceso CLI efímero recibe la contraseña, por su entrada estándar.
[$password, $uuid, $files] = json_decode(stream_get_contents(STDIN), true, flags: JSON_THROW_ON_ERROR);
$direction = $argv[1] ?? '';
$plan = array_map('basename', glob(database_path('migrations/*.php')));
$delta = ['2026_12_15_000008_agregar_descripcion_a_articulos.php'];
$link = ['2026_12_17_000009_vincular_necesidades.php'];
$purchase = $files === $link;
$incremental = $purchase || $files === $delta;
if (!in_array($direction, ['up', 'down'], true) || !$password || count($plan) !== 9
    || array_slice($plan, 7) !== [...$delta, ...$link] || (!$incremental && $files !== array_slice($plan, 0, 7))) {
    throw new RuntimeException('Argumentos de migración incorrectos.');
}

config(['database.default' => 'mysql', 'database.connections.mysql' => [
    'driver' => 'mysql', 'host' => '127.0.0.1', 'port' => 3306,
    'database' => 'san_rafael_restaurante', 'username' => 'sr_migrate',
    'password' => $password, 'charset' => 'utf8mb4',
    'collation' => 'utf8mb4_0900_ai_ci', 'strict' => true,
]]);
DB::purge('mysql');
$server = DB::selectOne("SELECT @@hostname AS hostname, @@server_uuid AS uuid, DATABASE() AS db, CURRENT_USER() AS actor,
    @@foreign_key_checks AS fk, VERSION() AS version,
    (SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE()) AS n");
// La identidad incremental solo ve las tablas del cambio.
// run.py verifica las 20 tablas con sr_app antes de otorgar esos permisos.
$visible = $incremental ? ($purchase ? 2 : 1) : ($direction === 'up' ? 0 : 20);
if ($server->uuid !== $uuid || $server->db !== 'san_rafael_restaurante'
    || $server->actor !== 'sr_migrate@127.0.0.1' || !$server->fk
    || !str_starts_with($server->version, '8.4.') || $server->n != $visible) {
    throw new RuntimeException('Destino, versión, controles o estado inicial incorrectos.');
}
if ($direction === 'down' && $server->hostname !== 'sr08-test') {
    throw new RuntimeException('Reversión reservada a la prueba aislada.');
}

foreach ($direction === 'up' ? $files : array_reverse($files) as $file) {
    $migration = require database_path('migrations/'.basename($file));
    $migration->{$direction}();
    echo "$direction $file\n";
}
