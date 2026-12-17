<?php

use App\Http\Controllers\SessionController;
use App\Http\Controllers\UserController;
use App\Http\Middleware\Access;
use Illuminate\Support\Facades\Route;

// The web middleware starts the local session and issues the CSRF cookie.
Route::get('/api/status', static fn () => response()
    ->json(['service' => 'san-rafael-restaurante', 'status' => 'ok'])
    ->header('Cache-Control', 'no-store'));

Route::prefix('api')->group(function () {
    Route::middleware(Access::class.':public')->group(function () {
        Route::get('sesion', [SessionController::class, 'show']);
        Route::post('sesion', [SessionController::class, 'login']);
        Route::delete('sesion', [SessionController::class, 'logout']);
    });
    Route::post('sesion/actividad', [SessionController::class, 'activity'])->middleware(Access::class);

    Route::prefix('usuarios')->middleware(Access::class.':admin')->group(function () {
        Route::get('/', [UserController::class, 'index']);
        Route::post('/', [UserController::class, 'store']);
        Route::put('{id}', [UserController::class, 'update'])->whereNumber('id');
        Route::patch('{id}/estado', [UserController::class, 'status'])->whereNumber('id');
        Route::put('{id}/clave', [UserController::class, 'reset'])->whereNumber('id');
    });
});

Route::prefix('api/carta')->middleware(Access::class)->controller(App\Http\Controllers\MenuController::class)
    ->group(function () {
        Route::get('/', 'index');
        Route::get('{id}/disponible', 'available')->whereNumber('id');
        Route::get('{id}/foto', 'photo')->whereNumber('id');
        Route::post('/', 'save');
        Route::post('{id}', 'save')->whereNumber('id');
        Route::patch('{id}/disponibilidad', 'status')->whereNumber('id');
    });

Route::prefix('api/atencion')->middleware(Access::class)->controller(App\Http\Controllers\AttentionController::class)
    ->group(function () {
        Route::get('/', 'room');
        Route::post('mesas/{mesa}/abrir', 'open')->whereNumber('mesa');
        Route::post('pedidos', 'draft');
        Route::put('pedidos/{pedido}', 'draft')->whereNumber('pedido');
        Route::post('pedidos/{pedido}/enviar', 'send')->whereNumber('pedido');
        Route::post('verificar', 'lookup');
    });

Route::post('api/canales/cocina', [App\Http\Controllers\AttentionController::class, 'subscribe'])
    ->middleware(Access::class);

Route::prefix('api')->middleware(Access::class)->controller(App\Http\Controllers\KitchenController::class)
    ->group(function () {
        Route::get('cocina', 'queue');
        Route::post('cocina/pedidos/{pedido}', 'resolve')->whereNumber('pedido');
        Route::get('cocina/avisos', 'notices');
        Route::get('canales/conexion', 'connection');
        Route::post('canales/atencion', 'subscribe');
    });

Route::prefix('api/caja')->middleware(Access::class)->controller(App\Http\Controllers\CashController::class)
    ->group(function () {
        Route::get('/', 'index');
        Route::get('cobros/{id}', 'payment')->whereNumber('id');
        Route::post('verificar', 'verify');
        Route::post('turnos', 'execute')->name('caja.abrir');
        Route::post('turnos/cerrar', 'execute')->name('caja.cerrar');
        Route::post('cobros', 'execute')->name('caja.cobrar');
        Route::post('comprobantes', 'execute')->name('caja.comprobante');
        Route::post('cuentas/anular', 'execute')->name('caja.anularCuenta');
        Route::post('cobros/anular', 'execute')->name('caja.anularCobro');
        Route::post('gastos-menores', 'execute')->name('caja.gasto');
    });

Route::prefix('api/compras')->middleware(Access::class)->controller(App\Http\Controllers\PurchaseController::class)
    ->group(function () {
        Route::get('/', 'index');
        Route::post('verificar', 'verify');
        Route::post('/', 'execute')->name('compras.registrar');
        foreach (['necesidades', 'importes', 'pagos', 'recepciones'] as $operation) {
            Route::post($operation, 'execute')->name('compras.'.$operation);
        }
    });

Route::prefix('api/inventario')->middleware(Access::class)->controller(App\Http\Controllers\InventoryController::class)
    ->group(function () {
        Route::get('/', 'index');
        Route::post('productos', 'execute')->name('inventario.producto');
        Route::put('productos/{id}', 'execute')->whereNumber('id')->name('inventario.editar');
        Route::post('salidas', 'execute')->name('inventario.salida');
        Route::post('verificar', 'verify');
    });

Route::prefix('api/gastos')->middleware(Access::class.':admin')->controller(App\Http\Controllers\ExpenseController::class)
    ->group(function () {
        Route::get('/', 'index');
        Route::post('/', 'execute')->name('gastos.crear');
        Route::put('{id}', 'execute')->whereNumber('id')->name('gastos.editar');
        Route::post('{id}/pago', 'execute')->whereNumber('id')->name('gastos.pagar');
        Route::post('categorias', 'execute')->name('gastos.categoria');
        Route::put('categorias/{id}', 'execute')->whereNumber('id')->name('gastos.renombrar');
        Route::post('verificar', 'verify');
    });

Route::get('api/reportes/{tipo}/{formato?}', App\Http\Controllers\ReportController::class)
    ->whereIn('formato', ['xlsx', 'pdf'])->middleware(Access::class);
