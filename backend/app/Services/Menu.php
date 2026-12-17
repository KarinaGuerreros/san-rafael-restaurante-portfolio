<?php

namespace App\Services;

use App\Models\User;
use Illuminate\Http\Request;
use Illuminate\Http\UploadedFile;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Storage;
use Illuminate\Validation\Rule;
use Illuminate\Validation\ValidationException;
use Throwable;

final class Menu
{
    public const CATEGORIES = [
        'Parrillas', 'Carnes', 'Pollo', 'Pescados', 'Entradas', 'Ensaladas', 'Bebidas', 'Postres',
    ];

    public function __construct(private Sessions $sessions) {}

    public function listing(): array
    {
        return [
            'categorias' => self::CATEGORIES,
            'articulos' => DB::table('articulos')->orderBy('nombre')->orderBy('id')
                ->get()->map($this->present(...))->all(),
        ];
    }

    private function present(object $row): array
    {
        return [
            'id' => $row->id,
            'tipo' => $row->tipo,
            'nombre' => $row->nombre,
            'descripcion' => $row->descripcion ?? null,
            'categoria' => $row->categoria,
            'precio' => $row->precio,
            'disponible' => (bool) $row->disponible,
            'foto' => $row->foto ? "/api/carta/$row->id/foto?v=".hash('sha256', $row->foto) : null,
            'revision' => hash('sha256', json_encode($row, JSON_THROW_ON_ERROR)),
        ];
    }

    // En una futura transacción de venta se debe volver a leer bajo bloqueo antes de confirmar.
    public function available(int $id): array
    {
        $query = DB::table('articulos')->where('id', $id);
        if (DB::transactionLevel() > 0) {
            $query->lockForUpdate();
        }
        $row = $query->first();
        abort_unless($row, 404);
        abort_unless($row->disponible, 409, 'El artículo no está disponible.');
        return $this->present($row);
    }

    private function validated(Request $request, bool $status): array
    {
        $rules = [
            'disponible' => 'required|boolean',
            'revision' => ['sometimes', 'string', 'size:64'],
        ];
        if (!$status) {
            $rules += [
                'tipo' => ['required', Rule::in(['PLATO', 'ADICIONAL'])],
                'nombre' => 'required|string|max:120',
                'categoria' => ['required_if:tipo,PLATO', 'prohibited_if:tipo,ADICIONAL',
                    'nullable', Rule::in(self::CATEGORIES)],
                'precio' => ['required', 'string', 'regex:/^(0|[1-9][0-9]{0,11})(\.[0-9]{1,2})?$/D'],
                'descripcion' => 'sometimes|nullable|string|max:255',
                'foto' => ['bail', 'sometimes', 'prohibited_if:tipo,ADICIONAL', 'file', 'max:900',
                    'mimetypes:image/jpeg,image/png,image/webp', 'extensions:jpg,jpeg,png,webp',
                    'dimensions:max_width=6000,max_height=6000'],
                'retirar_foto' => ['sometimes', 'boolean', 'prohibited_if:tipo,ADICIONAL'],
            ];
        }
        $values = $request->validate($rules, [
            'required' => 'Completa este campo.', 'in' => 'Selecciona una opción válida.',
            'categoria.required_if' => 'Selecciona una categoría del plato.',
            'nombre.max' => 'Usa hasta 120 caracteres.',
            'precio.regex' => 'Usa un precio en soles con hasta 12 enteros y dos decimales.',
            'descripcion.string' => 'La descripción debe ser texto.',
            'descripcion.max' => 'La descripción admite hasta 255 caracteres.',
            'foto.*' => 'Usa una imagen JPG, PNG o WebP de hasta 900 KB y 6000 × 6000 px.',
            'prohibited_if' => 'Este campo no corresponde a un adicional.',
        ]);
        if (isset($values['foto']) && $request->boolean('retirar_foto')) {
            throw ValidationException::withMessages(['foto' => 'Elige reemplazar o retirar la fotografía.']);
        }
        return $values;
    }

    public function save(Request $request, ?int $id, bool $status = false): array
    {
        abort_unless($request->user()->cargo === 'GERENTE', 403);
        $key = $request->header('Idempotency-Key');
        abort_unless(is_string($key) && preg_match('/^[a-f0-9]{32}$/D', $key), 400);
        $key = hex2bin($key);
        $data = $this->validated($request, $status);
        $photo = $data['foto'] ?? null;
        unset($data['foto']);
        $action = $status ? 'carta.estado' : ($id ? 'carta.editar' : 'carta.crear');
        ksort($data);
        $digest = hash('sha256', json_encode([$action, $id, $data,
            $photo ? hash_file('sha256', $photo->getPathname()) : null], JSON_THROW_ON_ERROR), true);

        $newPath = $oldPath = null;
        try {
            $result = DB::transaction(function () use ($request, $data, $action, $id, $key, $digest,
                $photo, &$newPath, &$oldPath) {
                $actor = User::sharedLock()->find($request->user()->id);
                abort_unless($this->sessions->valid($request, $actor), 401);
                abort_unless($actor->cargo === 'GERENTE', 403);

                $inserted = DB::table('solicitudes')->insertOrIgnore([
                    'clave' => $key, 'actor_id' => $actor->id, 'operacion' => $action, 'huella' => $digest,
                ]);
                $reservation = DB::table('solicitudes')->where('clave', $key);
                if (!$inserted) {
                    $previous = $reservation->lockForUpdate()->first();
                    abort_unless($previous && $previous->actor_id == $actor->id && $previous->resultado_id
                        && hash_equals($previous->huella, $digest), 409, 'La solicitud ya se utilizó.');
                    return ['id' => $previous->resultado_id];
                }

                $query = DB::table('articulos')->where('id', $id);
                $row = $id === null ? null : $query->lockForUpdate()->first();
                abort_if($id !== null && !$row, 404);
                if ($row) {
                    abort_if(isset($data['tipo']) && $row->tipo !== $data['tipo'], 409,
                        'El tipo de artículo no se puede cambiar.');
                    abort_if(isset($data['revision']) && $this->present($row)['revision'] !== $data['revision'],
                        409, 'El artículo cambió. Vuelve a abrirlo antes de guardar.');
                }
                unset($data['revision']);
                if ($photo || !empty($data['retirar_foto'])) {
                    $oldPath = $row?->foto;
                    $newPath = $photo ? $this->store($photo) : null;
                    $data['foto'] = $newPath;
                }
                unset($data['retirar_foto']);
                if ($row) {
                    $query->update($data);
                } else {
                    $id = DB::table('articulos')->insertGetId($data);
                }
                $reservation->update(['resultado_id' => $id]);
                return ['id' => $id];
            });
        } catch (Throwable $error) {
            if ($newPath) {
                $this->removeUnused($newPath);
            }
            throw $error;
        }
        if ($oldPath) {
            $this->removeUnused($oldPath);
        }
        return $result;
    }

    private function store(UploadedFile $file): string
    {
        $name = bin2hex(random_bytes(24)).'.'.$file->extension();
        $path = $file->storeAs('carta', $name, 'local');
        abort_unless($path, 503);
        return $path;
    }

    public function validPath(?string $path): bool
    {
        return $path && preg_match('~^carta/[a-f0-9]{48}\.(jpg|jpeg|png|webp)$~D', $path);
    }

    private function removeUnused(string $path): void
    {
        if ($this->validPath($path) && !DB::table('articulos')->where('foto', $path)->exists()) {
            Storage::disk('local')->delete($path);
        }
    }
}
