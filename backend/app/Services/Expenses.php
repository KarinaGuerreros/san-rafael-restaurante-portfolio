<?php

namespace App\Services;

use App\Models\User;
use Illuminate\Database\UniqueConstraintViolationException;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

final class Expenses
{
    public function __construct(private Sessions $sessions) {}

    private function revision(object $row): string
    {
        return hash('sha256', json_encode($row, JSON_THROW_ON_ERROR));
    }

    public function panel(): array
    {
        $categories = DB::table('categorias_gasto')->orderBy('nombre')->get();
        $expenses = DB::table('gastos')->orderByDesc('fecha')->orderByDesc('id')->get();
        foreach ([$categories, $expenses] as $rows) {
            foreach ($rows as $row) {
                $row->revision = $this->revision($row);
            }
        }
        return ['hoy' => now('America/Lima')->toDateString(), 'categorias' => $categories, 'gastos' => $expenses];
    }

    public function execute(Request $request, string $key, string $action, ?int $id, array $data): array
    {
        ksort($data);
        $hash = hash('sha256', json_encode([$action, $id, $data], JSON_THROW_ON_ERROR), true);
        return DB::transaction(function () use ($request, $key, $action, $id, $data, $hash) {
            $actor = User::sharedLock()->find($request->user()->id);
            abort_unless($this->sessions->valid($request, $actor), 401);
            abort_unless($actor->cargo === 'ADMINISTRADOR', 403);
            $new = DB::table('solicitudes')->insertOrIgnore([
                'clave' => $key, 'actor_id' => $actor->id, 'operacion' => $action, 'huella' => $hash,
            ]);
            $reservation = DB::table('solicitudes')->where('clave', $key);
            if (!$new) {
                $prior = $reservation->lockForUpdate()->first();
                abort_unless($prior && $prior->actor_id === $actor->id && $prior->operacion === $action &&
                    $prior->resultado_id && hash_equals($prior->huella, $hash), 409, 'Clave usada para otra operación.');
                return ['id' => $prior->resultado_id];
            }
            $category = in_array($action, ['gastos.categoria', 'gastos.renombrar'], true);
            $table = DB::table($category ? 'categorias_gasto' : 'gastos');
            if ($id !== null) {
                $row = (clone $table)->lockForUpdate()->find($id);
                abort_unless($row, 404);
                if (!$category) {
                    abort_if($row->tipo === 'MENOR_CAJA', 403);
                    abort_unless($row->estado === 'PENDIENTE', 409, 'El gasto ya fue pagado.');
                }
                abort_unless(hash_equals($this->revision($row), $data['revision']), 409, 'Los datos cambiaron. Actualiza antes de continuar.');
                unset($data['revision']);
            }
            if (isset($data['categoria_id'])) {
                abort_unless(DB::table('categorias_gasto')->sharedLock()->find($data['categoria_id']), 422);
            }
            if ($action === 'gastos.crear') {
                $data['registrado_por'] = $actor->id;
            }
            if (isset($data['pagado_el'])) {
                $data['estado'] = 'PAGADO';
                $data['pagado_por'] = $actor->id;
            }
            try {
                if ($id === null) {
                    $id = $table->insertGetId($data);
                } else {
                    $table->where('id', $id)->update($data);
                }
            } catch (UniqueConstraintViolationException) {
                abort(409, 'Ya existe una categoría con ese nombre.');
            }
            $reservation->update(['resultado_id' => $id]);
            return ['id' => $id];
        }, 3);
    }
}
