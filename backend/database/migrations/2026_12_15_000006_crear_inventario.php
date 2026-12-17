<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        DB::statement(<<<'SQL'
            CREATE TABLE recepciones (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `gerente_id` BIGINT UNSIGNED NOT NULL,
                `confirmada_en` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
                PRIMARY KEY (id),
                KEY ix_recepciones_01 (confirmada_en),
                KEY ix_recepciones_02 (gerente_id),
                CONSTRAINT fk_recepciones_01 FOREIGN KEY (gerente_id) REFERENCES usuarios (id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE lineas_recepcion (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `recepcion_id` BIGINT UNSIGNED NOT NULL,
                `linea_compra_id` BIGINT UNSIGNED NOT NULL,
                `recibida` DECIMAL(14,3) NOT NULL,
                `aceptada` DECIMAL(14,3) NOT NULL,
                `observacion_faltante` VARCHAR(255) NULL DEFAULT NULL,
                `motivo_devolucion` VARCHAR(255) NULL DEFAULT NULL,
                `vence_el` DATE NULL DEFAULT NULL,
                PRIMARY KEY (id),
                UNIQUE KEY uq_lineas_recepcion_01 (linea_compra_id),
                KEY ix_lineas_recepcion_01 (recepcion_id),
                KEY ix_lineas_recepcion_02 (vence_el),
                CONSTRAINT fk_lineas_recepcion_01 FOREIGN KEY (recepcion_id) REFERENCES recepciones (id),
                CONSTRAINT fk_lineas_recepcion_02 FOREIGN KEY (linea_compra_id) REFERENCES lineas_compra (id),
                CONSTRAINT ck_lineas_recepcion_01 CHECK (
                    observacion_faltante IS NULL OR CHAR_LENGTH(TRIM(observacion_faltante)) > 0
                ),
                CONSTRAINT ck_lineas_recepcion_02 CHECK (motivo_devolucion IS NULL OR CHAR_LENGTH(TRIM(motivo_devolucion)) > 0),
                CONSTRAINT ck_lineas_recepcion_03 CHECK (recibida >= 0),
                CONSTRAINT ck_lineas_recepcion_04 CHECK (aceptada >= 0),
                CONSTRAINT ck_lineas_recepcion_05 CHECK (aceptada <= recibida),
                CONSTRAINT ck_lineas_recepcion_06 CHECK (
                    (recibida > aceptada AND motivo_devolucion IS NOT NULL)
                    OR (recibida = aceptada AND motivo_devolucion IS NULL)
                )
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE salidas (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `gerente_id` BIGINT UNSIGNED NOT NULL,
                `tipo` VARCHAR(14) COLLATE utf8mb4_0900_bin NOT NULL,
                `motivo` VARCHAR(255) NULL DEFAULT NULL,
                `registrada_en` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
                PRIMARY KEY (id),
                KEY ix_salidas_01 (gerente_id),
                CONSTRAINT fk_salidas_01 FOREIGN KEY (gerente_id) REFERENCES usuarios (id),
                CONSTRAINT ck_salidas_01 CHECK (motivo IS NULL OR CHAR_LENGTH(TRIM(motivo)) > 0),
                CONSTRAINT ck_salidas_02 CHECK (tipo IN ('ENTREGA_COCINA','VENCIDO','MALOGRADO')),
                CONSTRAINT ck_salidas_03 CHECK (
                    (tipo = 'ENTREGA_COCINA' AND motivo IS NULL)
                    OR (tipo IN ('VENCIDO','MALOGRADO') AND motivo IS NOT NULL)
                )
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE consumos_recepcion (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `salida_id` BIGINT UNSIGNED NOT NULL,
                `linea_recepcion_id` BIGINT UNSIGNED NOT NULL,
                `cantidad` DECIMAL(14,3) NOT NULL,
                PRIMARY KEY (id),
                UNIQUE KEY uq_consumos_recepcion_01 (salida_id, linea_recepcion_id),
                KEY ix_consumos_recepcion_01 (linea_recepcion_id),
                CONSTRAINT fk_consumos_recepcion_01 FOREIGN KEY (salida_id) REFERENCES salidas (id),
                CONSTRAINT fk_consumos_recepcion_02 FOREIGN KEY (linea_recepcion_id) REFERENCES lineas_recepcion (id),
                CONSTRAINT ck_consumos_recepcion_01 CHECK (cantidad > 0)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);
    }

    public function down(): void
    {
        Schema::drop('consumos_recepcion');
        Schema::drop('salidas');
        Schema::drop('lineas_recepcion');
        Schema::drop('recepciones');
    }
};
