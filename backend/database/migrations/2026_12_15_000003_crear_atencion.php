<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        DB::statement(<<<'SQL'
            CREATE TABLE cuentas (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `modalidad` VARCHAR(8) COLLATE utf8mb4_0900_bin NOT NULL,
                `mesa_id` BIGINT UNSIGNED NULL DEFAULT NULL,
                `mozo_id` BIGINT UNSIGNED NOT NULL,
                `abierta_en` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
                `cerrada_en` DATETIME(6) NULL DEFAULT NULL,
                `mesa_activa` BIGINT UNSIGNED GENERATED ALWAYS AS (IF(cerrada_en IS NULL, mesa_id, NULL)) VIRTUAL,
                `nombre_entrega` VARCHAR(120) NULL DEFAULT NULL,
                `telefono` VARCHAR(32) NULL DEFAULT NULL,
                `direccion` VARCHAR(255) NULL DEFAULT NULL,
                `anulada_en` DATETIME(6) NULL DEFAULT NULL,
                `anulada_por` BIGINT UNSIGNED NULL DEFAULT NULL,
                `motivo_anulacion` VARCHAR(255) NULL DEFAULT NULL,
                PRIMARY KEY (id),
                UNIQUE KEY uq_cuentas_01 (mesa_activa),
                KEY ix_cuentas_01 (cerrada_en, abierta_en),
                KEY ix_cuentas_02 (mesa_id),
                KEY ix_cuentas_03 (mozo_id),
                KEY ix_cuentas_04 (anulada_por),
                CONSTRAINT fk_cuentas_01 FOREIGN KEY (mesa_id) REFERENCES mesas (id),
                CONSTRAINT fk_cuentas_02 FOREIGN KEY (mozo_id) REFERENCES usuarios (id),
                CONSTRAINT fk_cuentas_03 FOREIGN KEY (anulada_por) REFERENCES usuarios (id),
                CONSTRAINT ck_cuentas_01 CHECK (nombre_entrega IS NULL OR CHAR_LENGTH(TRIM(nombre_entrega)) > 0),
                CONSTRAINT ck_cuentas_02 CHECK (telefono IS NULL OR CHAR_LENGTH(TRIM(telefono)) > 0),
                CONSTRAINT ck_cuentas_03 CHECK (direccion IS NULL OR CHAR_LENGTH(TRIM(direccion)) > 0),
                CONSTRAINT ck_cuentas_04 CHECK (motivo_anulacion IS NULL OR CHAR_LENGTH(TRIM(motivo_anulacion)) > 0),
                CONSTRAINT ck_cuentas_05 CHECK (modalidad IN ('MESA','RECOJO','DELIVERY')),
                CONSTRAINT ck_cuentas_06 CHECK (
                    (modalidad = 'DELIVERY' AND nombre_entrega IS NOT NULL AND telefono IS NOT NULL AND direccion IS NOT NULL)
                    OR (modalidad <> 'DELIVERY' AND nombre_entrega IS NULL AND telefono IS NULL AND direccion IS NULL)
                ),
                CONSTRAINT ck_cuentas_07 CHECK (cerrada_en IS NULL OR cerrada_en >= abierta_en),
                CONSTRAINT ck_cuentas_08 CHECK ((motivo_anulacion IS NULL) = (anulada_en IS NULL)),
                CONSTRAINT ck_cuentas_09 CHECK (
                    anulada_en IS NULL OR (cerrada_en IS NOT NULL AND cerrada_en = anulada_en)
                )
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE pedidos (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `cuenta_id` BIGINT UNSIGNED NOT NULL,
                `mozo_id` BIGINT UNSIGNED NOT NULL,
                `observacion` VARCHAR(255) NULL DEFAULT NULL,
                `version` INT UNSIGNED NOT NULL DEFAULT 1,
                `estado_cocina` VARCHAR(14) COLLATE utf8mb4_0900_bin NULL DEFAULT NULL,
                `enviado_en` DATETIME(6) NULL DEFAULT NULL,
                `finalizado_en` DATETIME(6) NULL DEFAULT NULL,
                PRIMARY KEY (id),
                KEY ix_pedidos_01 (cuenta_id),
                KEY ix_pedidos_02 (estado_cocina, enviado_en),
                KEY ix_pedidos_03 (mozo_id),
                CONSTRAINT fk_pedidos_01 FOREIGN KEY (cuenta_id) REFERENCES cuentas (id),
                CONSTRAINT fk_pedidos_02 FOREIGN KEY (mozo_id) REFERENCES usuarios (id),
                CONSTRAINT ck_pedidos_01 CHECK (observacion IS NULL OR CHAR_LENGTH(TRIM(observacion)) > 0),
                CONSTRAINT ck_pedidos_02 CHECK (
                    estado_cocina IS NULL OR estado_cocina IN ('EN_PREPARACION','LISTO','CANCELADO')
                ),
                CONSTRAINT ck_pedidos_03 CHECK (
                    (estado_cocina IS NULL AND enviado_en IS NULL AND finalizado_en IS NULL)
                    OR (estado_cocina IS NOT NULL AND estado_cocina = 'EN_PREPARACION' AND enviado_en IS NOT NULL AND finalizado_en IS NULL)
                    OR (estado_cocina IS NOT NULL AND estado_cocina IN ('LISTO','CANCELADO')
                        AND enviado_en IS NOT NULL AND finalizado_en IS NOT NULL AND finalizado_en >= enviado_en)
                ),
                CONSTRAINT ck_pedidos_04 CHECK (version >= 1)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE lineas_pedido (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `pedido_id` BIGINT UNSIGNED NOT NULL,
                `articulo_id` BIGINT UNSIGNED NOT NULL,
                `nombre` VARCHAR(120) NOT NULL,
                `cantidad` INT UNSIGNED NOT NULL,
                `precio_unitario` DECIMAL(14,2) NOT NULL,
                PRIMARY KEY (id),
                KEY ix_lineas_pedido_01 (pedido_id),
                KEY ix_lineas_pedido_02 (articulo_id),
                CONSTRAINT fk_lineas_pedido_01 FOREIGN KEY (pedido_id) REFERENCES pedidos (id),
                CONSTRAINT fk_lineas_pedido_02 FOREIGN KEY (articulo_id) REFERENCES articulos (id),
                CONSTRAINT ck_lineas_pedido_01 CHECK (CHAR_LENGTH(TRIM(nombre)) > 0),
                CONSTRAINT ck_lineas_pedido_02 CHECK (precio_unitario >= 0),
                CONSTRAINT ck_lineas_pedido_03 CHECK (cantidad > 0)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);
    }

    public function down(): void
    {
        Schema::drop('lineas_pedido');
        Schema::drop('pedidos');
        Schema::drop('cuentas');
    }
};
