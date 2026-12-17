<?php

use App\Services\Users;
use Illuminate\Support\Facades\Artisan;
use Illuminate\Support\Facades\Cache;
use Illuminate\Validation\ValidationException;

Artisan::command('usuarios:inicial', function (Users $users) {
    $name = $this->ask('Nombre');
    $login = $this->ask('Usuario');
    $password = $this->secret('Contraseña', false);
    if (!$name || !$login || !$password || $password !== $this->secret('Repite la contraseña', false)) {
        $this->error('Completa los campos y confirma la contraseña.');
        return 1;
    }
    try {
        Cache::lock('usuarios:inicial', 30)->block(5, fn () => $users->firstAdmin($name, $login, $password));
    } catch (ValidationException|LogicException $e) {
        $this->error($e->getMessage());
        return 1;
    }
    $this->info('Administrador inicial creado.');
})->purpose('Crear el primer Administrador solo si no hay usuarios');
