<?php

namespace App\Services;

use App\Models\User;
use Illuminate\Database\UniqueConstraintViolationException;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Validator;
use Illuminate\Support\Facades\Hash;
use Illuminate\Validation\Rule;
use Illuminate\Validation\ValidationException;

final class Users
{
    private const ROLES = ['ADMINISTRADOR', 'GERENTE', 'CAJERO', 'ATENCION', 'COCINA'];

    public function __construct(private Sessions $sessions) {}

    public function listing(): array
    {
        return User::select('id', 'nombre', 'login', 'cargo', 'activo')
            ->addSelect(['creado_en' => DB::table('solicitudes')->select('registrada_en')
                ->whereColumn('resultado_id', 'usuarios.id')->where('operacion', 'usuarios.crear')
                ->orderBy('registrada_en')->limit(1)])
            ->orderBy('id')->get()->toArray();
    }

    private function fields(string $action, array $input): array
    {
        $profile = ['nombre' => 'required|string|max:120', 'login' => 'required|string|max:80',
            'cargo' => ['required', 'string', Rule::in(self::ROLES)]];
        $password = ['password' => ['required', 'string', 'min:8', function ($attribute, $value, $fail) {
            if (!is_string($value) || strlen($value) > 72 || str_contains($value, "\0")) {
                $fail('La contraseña admite hasta 72 bytes y no admite caracteres nulos.');
            }
        }]];
        $rules = match ($action) {
            'crear' => $profile + $password,
            'editar' => $profile,
            'estado' => ['activo' => 'required|boolean:strict'],
            'clave' => $password,
        };
        return Validator::make($input, $rules, [
            'required' => 'Completa este campo.', 'string' => 'Introduce texto.',
            'max' => 'Usa hasta :max caracteres.', 'in' => 'Selecciona un cargo válido.',
            'min' => 'Usa al menos :min caracteres.', 'boolean' => 'Selecciona un estado válido.',
        ])->validate();
    }

    public function firstAdmin(string $name, string $login, string $password): void
    {
        $data = $this->fields('crear', ['nombre' => trim($name), 'login' => trim($login),
            'cargo' => 'ADMINISTRADOR', 'password' => $password]);
        DB::transaction(function () use ($data) {
            if (User::exists()) {
                throw new \LogicException('La instalación ya tiene usuarios.');
            }
            $data['password'] = Hash::make($data['password']);
            $user = new User();
            $user->forceFill($data)->save();
            $this->record(random_bytes(16), $user->id, 'crear', random_bytes(32), $user->id);
        });
    }

    private function record(string $key, int $actor, string $action, string $digest, int $id): void
    {
        DB::table('solicitudes')->insert([
            'clave' => $key, 'actor_id' => $actor, 'operacion' => 'usuarios.'.$action,
            'huella' => $digest, 'resultado_id' => $id,
        ]);
    }

    public function write(Request $request, string $action, ?int $id): array
    {
        $key = $request->header('Idempotency-Key');
        abort_unless(is_string($key) && preg_match('/^[a-f0-9]{32}$/D', $key), 400);
        $key = hex2bin($key);
        $data = $this->fields($action, $request->all());
        ksort($data);
        $digest = hash_hmac('sha256', json_encode([$action, $id, $data], JSON_THROW_ON_ERROR),
            config('app.key'), true);

        try {
            return DB::transaction(function () use ($request, $action, $id, $key, $digest, $data) {
                // Una sola lista pequeña. Orden estable incluso al modificar al último administrador.
                $users = User::orderBy('id')->lockForUpdate()->get()->keyBy('id');
                $actor = $users->get($request->user()->id);
                abort_unless($this->sessions->valid($request, $actor), 401);
                abort_unless($actor->cargo === 'ADMINISTRADOR', 403);

                $previous = DB::table('solicitudes')->where('clave', $key)->first();
                if ($previous) {
                    abort_unless($previous->actor_id == $actor->id && hash_equals($previous->huella, $digest),
                        409, 'Esta solicitud ya se utilizó para otra operación.');
                    return ['id' => $previous->resultado_id];
                }

                $user = $id === null ? new User() : $users->get($id);
                abort_unless($user, 404);
                if (isset($data['password'])) {
                    $data['password'] = Hash::make($data['password']);
                }
                $user->forceFill($data);
                if (!$users->contains(fn (User $u) => $u->activo && $u->cargo === 'ADMINISTRADOR')) {
                    abort(409, 'Debe quedar al menos un Administrador activo.');
                }
                if ($id && $user->isDirty(['cargo', 'password', 'activo'])) {
                    $this->sessions->revoke($user);
                }
                $user->save();
                $this->record($key, $actor->id, $action, $digest, $user->id);
                return ['id' => $user->id];
            }, 3);
        } catch (UniqueConstraintViolationException $e) {
            if (str_contains($e->getMessage(), 'uq_usuarios_02')) {
                throw ValidationException::withMessages(['cargo' => 'Ya existe una cuenta compartida de Cocina.']);
            }
            if (str_contains($e->getMessage(), 'uq_usuarios_01')) {
                throw ValidationException::withMessages(['login' => 'Este usuario ya existe.']);
            }
            abort(409, 'Solicitud en conflicto. Vuelve a consultar los usuarios.');
        }
    }
}
