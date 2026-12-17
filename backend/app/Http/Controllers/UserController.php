<?php

namespace App\Http\Controllers;

use App\Services\Users;
use Illuminate\Http\Request;

final class UserController
{
    public function __construct(private Users $users) {}

    public function index(): array
    {
        return ['usuarios' => $this->users->listing()];
    }

    public function store(Request $request): array
    {
        return $this->users->write($request, 'crear', null);
    }

    public function update(Request $request, int $id): array
    {
        return $this->users->write($request, 'editar', $id);
    }

    public function status(Request $request, int $id): array
    {
        return $this->users->write($request, 'estado', $id);
    }

    public function reset(Request $request, int $id): array
    {
        return $this->users->write($request, 'clave', $id);
    }
}
