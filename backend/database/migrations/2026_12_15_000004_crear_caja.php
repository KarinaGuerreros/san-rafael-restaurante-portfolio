<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        DB::statement(<<<'SQL'
            CREATE TABLE turnos_caja (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `fecha` DATE NOT NULL,
                `numero` TINYINT UNSIGNED NOT NULL,
                `cajero_id` BIGINT UNSIGNED NOT NULL,
                `dinero_inicial` DECIMAL(14,2) NOT NULL,
                `abierto_en` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
                `cerrado_en` DATETIME(6) NULL DEFAULT NULL,
                PRIMARY KEY (id),
                UNIQUE KEY uq_turnos_caja_01 (fecha, numero),
                KEY ix_turnos_caja_01 (cajero_id, cerrado_en),
                CONSTRAINT fk_turnos_caja_01 FOREIGN KEY (cajero_id) REFERENCES usuarios (id),
                CONSTRAINT ck_turnos_caja_01 CHECK (dinero_inicial >= 0),
                CONSTRAINT ck_turnos_caja_02 CHECK (numero IN (1,2)),
                CONSTRAINT ck_turnos_caja_03 CHECK (cerrado_en IS NULL OR cerrado_en >= abierto_en)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE cobros (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `cuenta_id` BIGINT UNSIGNED NOT NULL,
                `turno_id` BIGINT UNSIGNED NOT NULL,
                `medio` VARCHAR(8) COLLATE utf8mb4_0900_bin NOT NULL,
                `importe` DECIMAL(14,2) NOT NULL,
                `cobrado_en` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
                `anulado_en` DATETIME(6) NULL DEFAULT NULL,
                `anulado_por` BIGINT UNSIGNED NULL DEFAULT NULL,
                `motivo_anulacion` VARCHAR(255) NULL DEFAULT NULL,
                PRIMARY KEY (id),
                UNIQUE KEY uq_cobros_01 (cuenta_id),
                KEY ix_cobros_01 (turno_id, cobrado_en),
                KEY ix_cobros_02 (cobrado_en),
                KEY ix_cobros_03 (anulado_por),
                CONSTRAINT fk_cobros_01 FOREIGN KEY (cuenta_id) REFERENCES cuentas (id),
                CONSTRAINT fk_cobros_02 FOREIGN KEY (turno_id) REFERENCES turnos_caja (id),
                CONSTRAINT fk_cobros_03 FOREIGN KEY (anulado_por) REFERENCES usuarios (id),
                CONSTRAINT ck_cobros_01 CHECK (motivo_anulacion IS NULL OR CHAR_LENGTH(TRIM(motivo_anulacion)) > 0),
                CONSTRAINT ck_cobros_02 CHECK (medio IN ('EFECTIVO','YAPE','PLIN','TARJETA')),
                CONSTRAINT ck_cobros_03 CHECK (importe >= 0),
                CONSTRAINT ck_cobros_04 CHECK ((anulado_en IS NULL) = (motivo_anulacion IS NULL)),
                CONSTRAINT ck_cobros_05 CHECK (anulado_en IS NULL OR anulado_en >= cobrado_en)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE comprobantes (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `cuenta_id` BIGINT UNSIGNED NOT NULL,
                `tipo` VARCHAR(7) COLLATE utf8mb4_0900_bin NOT NULL,
                `numero` VARCHAR(64) COLLATE utf8mb4_0900_bin NULL DEFAULT NULL,
                `ruc` VARCHAR(11) COLLATE utf8mb4_0900_bin NULL DEFAULT NULL,
                `razon_social` VARCHAR(255) NULL DEFAULT NULL,
                `registrado_por` BIGINT UNSIGNED NOT NULL,
                `registrado_en` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
                PRIMARY KEY (id),
                UNIQUE KEY uq_comprobantes_01 (cuenta_id),
                KEY ix_comprobantes_01 (registrado_por),
                CONSTRAINT fk_comprobantes_01 FOREIGN KEY (cuenta_id) REFERENCES cuentas (id),
                CONSTRAINT fk_comprobantes_02 FOREIGN KEY (registrado_por) REFERENCES usuarios (id),
                CONSTRAINT ck_comprobantes_01 CHECK (numero IS NULL OR CHAR_LENGTH(TRIM(numero)) > 0),
                CONSTRAINT ck_comprobantes_02 CHECK (ruc IS NULL OR CHAR_LENGTH(TRIM(ruc)) > 0),
                CONSTRAINT ck_comprobantes_03 CHECK (razon_social IS NULL OR CHAR_LENGTH(TRIM(razon_social)) > 0),
                CONSTRAINT ck_comprobantes_04 CHECK (tipo IN ('BOLETA','FACTURA')),
                CONSTRAINT ck_comprobantes_05 CHECK (
                    (tipo = 'BOLETA' AND ruc IS NULL AND razon_social IS NULL)
                    OR (tipo = 'FACTURA' AND ruc IS NOT NULL AND CHAR_LENGTH(ruc) = 11
                        AND REGEXP_LIKE(ruc, '^[0-9]{11}$') AND razon_social IS NOT NULL)
                )
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);
    }

    public function down(): void
    {
        Schema::drop('comprobantes');
        Schema::drop('cobros');
        Schema::drop('turnos_caja');
    }
};
