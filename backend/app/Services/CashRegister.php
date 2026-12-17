<?php

namespace App\Services;

use App\Models\User;
use Illuminate\Database\UniqueConstraintViolationException;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

final class CashRegister
{
    public const ROLES = [
        'caja.abrir' => 'CAJERO', 'caja.cerrar' => 'CAJERO', 'caja.cobrar' => 'CAJERO',
        'caja.comprobante' => 'CAJERO', 'caja.anularCuenta' => 'GERENTE',
        'caja.anularCobro' => 'GERENTE', 'caja.gasto' => 'GERENTE',
    ];

    public function __construct(private Sessions $sessions, private CashBills $bills) {}

    public function panel(User $actor): array
    {
        $manager = $actor->cargo === 'GERENTE';
        $shifts = DB::table('turnos_caja as t')->join('usuarios as u', 'u.id', '=', 't.cajero_id')
            ->whereNull('t.cerrado_en')->when(!$manager, fn ($q) => $q->where('t.cajero_id', $actor->id))
            ->orderBy('t.id')->get(['t.id', 't.numero', 't.fecha', 't.abierto_en', 'u.nombre as cajero']);
        $bills = $manager || $shifts->isNotEmpty() ? $this->bills->open() : collect();
        if (!$manager) {
            $bills = $bills->where('cobrable', true)->values();
        }
        $payments = DB::table('cobros')->whereIn('turno_id', $shifts->pluck('id'))->orderByDesc('id')
            ->get(['id', 'turno_id', 'cuenta_id', 'medio', 'importe', 'cobrado_en', 'anulado_en']);
        $documents = $manager ? [] : DB::table('comprobantes')
            ->whereIn('cuenta_id', $payments->pluck('cuenta_id')->merge($bills->pluck('id')))
            ->get(['cuenta_id', 'tipo', 'numero', 'ruc', 'razon_social']);
        $expenses = DB::table('gastos')->where('tipo', 'MENOR_CAJA')->whereIn('turno_id', $shifts->pluck('id'))
            ->orderByDesc('id')->get(['id', 'turno_id', 'fecha', 'concepto', 'importe']);
        return [
            'fecha' => now('America/Lima')->toDateString(), 'turnos' => $shifts, 'cuentas' => $bills,
            'cobros' => $payments, 'comprobantes' => $documents, 'gastos' => $expenses,
            'categorias' => $manager ? DB::table('categorias_gasto')->orderBy('nombre')->pluck('nombre') : [],
        ];
    }

    public function payment(int $id): array
    {
        $payment = DB::table('cobros')->find($id);
        abort_unless($payment, 404);
        return ['cobro' => $payment, 'cuenta' => $this->bills->one($payment->cuenta_id)];
    }

    private function key(Request $request): string
    {
        $key = $request->header('Idempotency-Key');
        abort_unless(is_string($key) && preg_match('/^[a-f0-9]{32}$/D', $key), 400);
        return hex2bin($key);
    }

    public function verify(Request $request, string $role): array
    {
        $row = DB::table('solicitudes')->where('clave', $this->key($request))
            ->where('actor_id', $request->user()->id)->whereIn('operacion', array_keys(self::ROLES, $role))
            ->first(['operacion', 'resultado_id']);
        return ['resultado' => $row];
    }

    public function execute(Request $request, string $action, array $data): array
    {
        $key = $this->key($request);
        ksort($data);
        $hash = hash('sha256', json_encode([$action, $data], JSON_THROW_ON_ERROR), true);
        return DB::transaction(function () use ($request, $action, $data, $key, $hash) {
            // El bloqueo exclusivo serializa dos aperturas incluso si todavía no hay turnos.
            $users = $action === 'caja.abrir' ? User::lockForUpdate() : User::sharedLock();
            $actor = $users->find($request->user()->id);
            abort_unless($this->sessions->valid($request, $actor), 401);
            abort_unless($actor->cargo === self::ROLES[$action], 403);
            $new = DB::table('solicitudes')->insertOrIgnore([
                'clave' => $key, 'actor_id' => $actor->id, 'operacion' => $action, 'huella' => $hash,
            ]);
            $reservation = DB::table('solicitudes')->where('clave', $key);
            if (!$new) {
                $prior = $reservation->lockForUpdate()->first();
                abort_unless($prior && $prior->actor_id === $actor->id && $prior->resultado_id &&
                    hash_equals($prior->huella, $hash), 409, 'La clave corresponde a otra operación.');
                return ['id' => $prior->resultado_id];
            }
            if (isset($data['turno_id'])) {
                $shift = DB::table('turnos_caja')->lockForUpdate()->find($data['turno_id']);
                abort_unless($shift, 404);
                abort_if($actor->cargo === 'CAJERO' && $shift->cajero_id !== $actor->id, 403);
                abort_if($shift->cerrado_en, 409, 'El turno ya está cerrado.');
            }
            $id = match ($action) {
                'caja.abrir' => $this->open($actor->id, $data),
                'caja.cerrar' => $this->close($shift),
                'caja.cobrar', 'caja.anularCuenta' => $this->settle($actor->id, $data, $action === 'caja.cobrar'),
                'caja.comprobante' => $this->document($actor->id, $data),
                'caja.anularCobro' => $this->voidPayment($actor->id, $data),
                'caja.gasto' => $this->expense($actor->id, $shift, $data),
            };
            $reservation->update(['resultado_id' => $id]);
            return ['id' => $id];
        }, 3);
    }

    private function open(int $actor, array $data): int
    {
        abort_if(DB::table('turnos_caja')->where('cajero_id', $actor)->whereNull('cerrado_en')->exists(),
            409, 'Ya tienes una caja abierta.');
        try {
            return DB::table('turnos_caja')->insertGetId($data + [
                'fecha' => now('America/Lima')->toDateString(), 'cajero_id' => $actor,
            ]);
        } catch (UniqueConstraintViolationException) {
            abort(409, 'Ese turno del día ya fue registrado.');
        }
    }

    private function close(object $shift): int
    {
        // Las cuentas aún no cobradas son comunes a todos los turnos abiertos.
        abort_if($this->bills->open(true)->contains('cobrable', true), 409,
            'Quedan cuentas por cobrar. Revisa el salón antes de cerrar.');
        DB::table('turnos_caja')->where('id', $shift->id)->update(['cerrado_en' => DB::raw('CURRENT_TIMESTAMP(6)')]);
        return $shift->id;
    }

    private function settle(int $actor, array $data, bool $pay): int
    {
        $id = $data['cuenta_id'];
        $account = $this->bills->lock($id);
        abort_if($account->cerrada_en, 409, 'La cuenta ya está cerrada.');
        $bill = $this->bills->one($id, true);
        abort_if(DB::table('cobros')->where('cuenta_id', $id)->lockForUpdate()->first(), 409, 'Ya existe un cobro.');
        abort_unless(hash_equals($bill->revision, $data['revision']), 409, 'La cuenta cambió. Revisa el detalle.');
        $at = DB::scalar('SELECT CURRENT_TIMESTAMP(6)');
        $closing = ['cerrada_en' => $at];
        if ($pay) {
            abort_unless($bill->cobrable, 409, 'Hay borradores o faltan consumos enviados.');
            abort_unless($bill->total === $data['importe'], 409, 'Se requiere el importe total de la cuenta.');
            $result = DB::table('cobros')->insertGetId([
                'cuenta_id' => $id, 'turno_id' => $data['turno_id'], 'medio' => $data['medio'],
                'importe' => $bill->total, 'cobrado_en' => $at,
            ]);
        } else {
            abort_if($bill->preparando, 409, 'Hay pedidos en preparación.');
            $closing += ['anulada_en' => $at, 'anulada_por' => $actor, 'motivo_anulacion' => $data['motivo']];
            $result = $id;
        }
        DB::table('cuentas')->where('id', $id)->update($closing);
        return $result;
    }

    private function document(int $actor, array $data): int
    {
        $id = $data['cuenta_id'];
        $account = $this->bills->lock($id);
        if ($account->cerrada_en) {
            $payment = DB::table('cobros')->where('cuenta_id', $id)->lockForUpdate()->first();
            abort_unless($payment && $payment->turno_id === $data['turno_id'], 403);
            abort_if($payment->anulado_en, 409, 'El cobro fue anulado.');
        } else {
            abort_unless($this->bills->one($id, true)->cobrable, 409, 'La cuenta no está habilitada.');
        }
        unset($data['turno_id']);
        $existing = DB::table('comprobantes')->where('cuenta_id', $id)->lockForUpdate()->first();
        if (!$existing) {
            return DB::table('comprobantes')->insertGetId($data + ['registrado_por' => $actor]);
        }
        foreach (['tipo', 'ruc', 'razon_social'] as $field) {
            abort_unless($existing->$field === ($data[$field] ?? null), 409, 'La referencia externa cambió.');
        }
        $number = $data['numero'] ?? null;
        abort_if($existing->numero !== null && $existing->numero !== $number, 409, 'El número ya está registrado.');
        if ($existing->numero === null && $number !== null) {
            DB::table('comprobantes')->where('id', $existing->id)->update(['numero' => $number]);
        }
        return $existing->id;
    }

    private function voidPayment(int $actor, array $data): int
    {
        $id = $data['cobro_id'];
        $reference = DB::table('cobros')->find($id, ['cuenta_id', 'turno_id']);
        abort_unless($reference, 404);
        DB::table('turnos_caja')->lockForUpdate()->find($reference->turno_id);
        $this->bills->lock($reference->cuenta_id);
        $payment = DB::table('cobros')->lockForUpdate()->find($id);
        abort_if($payment->anulado_en, 409, 'El cobro ya fue anulado.');
        DB::table('cobros')->where('id', $id)->update([
            'anulado_en' => DB::raw('CURRENT_TIMESTAMP(6)'), 'anulado_por' => $actor,
            'motivo_anulacion' => $data['motivo'],
        ]);
        return $id;
    }

    private function expense(int $actor, object $shift, array $data): int
    {
        abort_if($data['importe'] === '0.00', 422);
        // La suficiencia se comprueba bajo el bloqueo del turno y solo al desembolsar.
        $cash = DB::table('cobros')->where('turno_id', $shift->id)->where('medio', 'EFECTIVO')
            ->whereNull('anulado_en')->sum('importe');
        $used = DB::table('gastos')->where('turno_id', $shift->id)->where('tipo', 'MENOR_CAJA')->sum('importe');
        $available = bcsub(bcadd($shift->dinero_inicial, (string) $cash, 2), (string) $used, 2);
        abort_if(bccomp($data['importe'], $available, 2) > 0, 409, 'El gasto supera el efectivo disponible.');
        $categories = DB::table('categorias_gasto');
        $categories->insertOrIgnore(['nombre' => $data['categoria']]);
        $category = $categories->where('nombre', $data['categoria'])->value('id');
        unset($data['categoria']);
        return DB::table('gastos')->insertGetId($data + [
            'categoria_id' => $category, 'tipo' => 'MENOR_CAJA', 'registrado_por' => $actor,
            'estado' => 'PAGADO', 'medio' => 'EFECTIVO', 'pagado_por' => $actor, 'pagado_el' => $data['fecha'],
        ]);
    }
}
