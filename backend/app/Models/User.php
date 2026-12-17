<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Attributes\Hidden;
use Illuminate\Foundation\Auth\User as Authenticatable;

#[Hidden(['password'])]
class User extends Authenticatable
{
    protected $table = 'usuarios';
    protected $rememberTokenName = null;
    public $timestamps = false;

    protected function casts(): array
    {
        return ['password' => 'hashed', 'activo' => 'boolean'];
    }
}
