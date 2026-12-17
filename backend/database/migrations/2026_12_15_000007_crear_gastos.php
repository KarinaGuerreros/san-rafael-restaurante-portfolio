<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        DB::statement(<<<'SQL'
            CREATE TABLE categorias_gasto (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `nombre` VARCHAR(100) NOT NULL,
                PRIMARY KEY (id),
                UNIQUE KEY uq_categorias_gasto_01 (nombre),
                CONSTRAINT ck_categorias_gasto_01 CHECK (CHAR_LENGTH(TRIM(nombre)) > 0)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE gastos (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `categoria_id` BIGINT UNSIGNED NOT NULL,
                `tipo` VARCHAR(15) COLLATE utf8mb4_0900_bin NOT NULL,
                `concepto` VARCHAR(255) NOT NULL,
                `importe` DECIMAL(14,2) NOT NULL,
                `fecha` DATE NOT NULL,
                `codigo_comprobante` VARCHAR(64) COLLATE utf8mb4_0900_bin NOT NULL,
                `registrado_por` BIGINT UNSIGNED NOT NULL,
                `turno_id` BIGINT UNSIGNED NULL DEFAULT NULL,
                `estado` VARCHAR(9) COLLATE utf8mb4_0900_bin NOT NULL DEFAULT 'PENDIENTE',
                `pagado_el` DATE NULL DEFAULT NULL,
                `medio` VARCHAR(40) NULL DEFAULT NULL,
                `pagado_por` BIGINT UNSIGNED NULL DEFAULT NULL,
                PRIMARY KEY (id),
                KEY ix_gastos_01 (fecha),
                KEY ix_gastos_02 (tipo, fecha),
                KEY ix_gastos_03 (turno_id, fecha),
                KEY ix_gastos_04 (pagado_el),
                KEY ix_gastos_05 (categoria_id),
                KEY ix_gastos_06 (registrado_por),
                KEY ix_gastos_07 (pagado_por),
                CONSTRAINT fk_gastos_01 FOREIGN KEY (categoria_id) REFERENCES categorias_gasto (id),
                CONSTRAINT fk_gastos_02 FOREIGN KEY (registrado_por) REFERENCES usuarios (id),
                CONSTRAINT fk_gastos_03 FOREIGN KEY (turno_id) REFERENCES turnos_caja (id),
                CONSTRAINT fk_gastos_04 FOREIGN KEY (pagado_por) REFERENCES usuarios (id),
                CONSTRAINT ck_gastos_01 CHECK (CHAR_LENGTH(TRIM(concepto)) > 0),
                CONSTRAINT ck_gastos_02 CHECK (CHAR_LENGTH(TRIM(codigo_comprobante)) > 0),
                CONSTRAINT ck_gastos_03 CHECK (medio IS NULL OR CHAR_LENGTH(TRIM(medio)) > 0),
                CONSTRAINT ck_gastos_04 CHECK (tipo IN ('GENERAL','EXTRAORDINARIO','MENOR_CAJA')),
                CONSTRAINT ck_gastos_05 CHECK (estado IN ('PENDIENTE','PAGADO')),
                CONSTRAINT ck_gastos_06 CHECK (
                    ((estado = 'PENDIENTE' AND pagado_el IS NULL AND medio IS NULL)
                     OR (estado = 'PAGADO' AND pagado_el IS NOT NULL AND medio IS NOT NULL))
                    AND (tipo <> 'MENOR_CAJA' OR (estado = 'PAGADO' AND medio = 'EFECTIVO'))
                ),
                CONSTRAINT ck_gastos_07 CHECK (importe > 0)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);
    }

    public function down(): void
    {
        Schema::drop('gastos');
        Schema::drop('categorias_gasto');
    }
};
