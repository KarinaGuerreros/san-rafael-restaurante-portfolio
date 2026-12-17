<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        DB::statement(<<<'SQL'
            CREATE TABLE productos (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `nombre` VARCHAR(120) NOT NULL,
                `categoria` VARCHAR(20) COLLATE utf8mb4_0900_bin NOT NULL,
                `unidad` VARCHAR(8) COLLATE utf8mb4_0900_bin NOT NULL,
                `clasificacion` VARCHAR(12) COLLATE utf8mb4_0900_bin NOT NULL,
                PRIMARY KEY (id),
                KEY ix_productos_01 (nombre),
                CONSTRAINT ck_productos_01 CHECK (CHAR_LENGTH(TRIM(nombre)) > 0),
                CONSTRAINT ck_productos_02 CHECK (
                    categoria IN ('CARNES','POLLO','PESCADOS_MARISCOS','VERDURAS','FRUTAS','BEBIDAS','ABARROTES','LIMPIEZA','OTROS')
                ),
                CONSTRAINT ck_productos_03 CHECK (unidad IN ('KG','UNIDAD','PAQUETE','CAJA','LITRO')),
                CONSTRAINT ck_productos_04 CHECK (clasificacion IN ('REFRIGERADO','CONGELADO','SECO')),
                CONSTRAINT ck_productos_05 CHECK (categoria <> 'CARNES' OR unidad = 'KG')
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE necesidades (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `fecha` DATE NOT NULL,
                `producto_id` BIGINT UNSIGNED NOT NULL,
                `cantidad` DECIMAL(14,3) NOT NULL,
                `gerente_id` BIGINT UNSIGNED NOT NULL,
                PRIMARY KEY (id),
                KEY ix_necesidades_01 (fecha),
                KEY ix_necesidades_02 (producto_id),
                KEY ix_necesidades_03 (gerente_id),
                CONSTRAINT fk_necesidades_01 FOREIGN KEY (producto_id) REFERENCES productos (id),
                CONSTRAINT fk_necesidades_02 FOREIGN KEY (gerente_id) REFERENCES usuarios (id),
                CONSTRAINT ck_necesidades_01 CHECK (cantidad > 0)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE compras (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `fecha` DATE NOT NULL,
                `registrada_por` BIGINT UNSIGNED NOT NULL,
                `total_manual` DECIMAL(14,2) NULL DEFAULT NULL,
                `estado` VARCHAR(18) COLLATE utf8mb4_0900_bin NOT NULL DEFAULT 'PENDIENTE_DE_PAGO',
                `medio` VARCHAR(13) COLLATE utf8mb4_0900_bin NULL DEFAULT NULL,
                `pagada_en` DATETIME(6) NULL DEFAULT NULL,
                `pagada_por` BIGINT UNSIGNED NULL DEFAULT NULL,
                PRIMARY KEY (id),
                KEY ix_compras_01 (fecha),
                KEY ix_compras_02 (registrada_por),
                KEY ix_compras_03 (pagada_por),
                CONSTRAINT fk_compras_01 FOREIGN KEY (registrada_por) REFERENCES usuarios (id),
                CONSTRAINT fk_compras_02 FOREIGN KEY (pagada_por) REFERENCES usuarios (id),
                CONSTRAINT ck_compras_01 CHECK (total_manual IS NULL OR total_manual >= 0),
                CONSTRAINT ck_compras_02 CHECK (estado IN ('PENDIENTE_DE_PAGO','PAGADA')),
                CONSTRAINT ck_compras_03 CHECK (medio IS NULL OR medio IN ('EFECTIVO','TRANSFERENCIA')),
                CONSTRAINT ck_compras_04 CHECK (
                    (estado = 'PENDIENTE_DE_PAGO' AND medio IS NULL AND pagada_en IS NULL)
                    OR (estado = 'PAGADA' AND medio IS NOT NULL AND pagada_en IS NOT NULL AND total_manual IS NOT NULL)
                )
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE lineas_compra (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `compra_id` BIGINT UNSIGNED NOT NULL,
                `producto_id` BIGINT UNSIGNED NOT NULL,
                `proveedor` VARCHAR(160) NOT NULL,
                `cantidad` DECIMAL(14,3) NOT NULL,
                `precio_manual` DECIMAL(16,4) NULL DEFAULT NULL,
                `importe_manual` DECIMAL(14,2) NULL DEFAULT NULL,
                PRIMARY KEY (id),
                KEY ix_lineas_compra_01 (compra_id),
                KEY ix_lineas_compra_02 (producto_id),
                CONSTRAINT fk_lineas_compra_01 FOREIGN KEY (compra_id) REFERENCES compras (id),
                CONSTRAINT fk_lineas_compra_02 FOREIGN KEY (producto_id) REFERENCES productos (id),
                CONSTRAINT ck_lineas_compra_01 CHECK (CHAR_LENGTH(TRIM(proveedor)) > 0),
                CONSTRAINT ck_lineas_compra_02 CHECK (precio_manual IS NULL OR precio_manual >= 0),
                CONSTRAINT ck_lineas_compra_03 CHECK (importe_manual IS NULL OR importe_manual >= 0),
                CONSTRAINT ck_lineas_compra_04 CHECK (cantidad > 0),
                CONSTRAINT ck_lineas_compra_05 CHECK ((precio_manual IS NULL) = (importe_manual IS NULL))
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);
    }

    public function down(): void
    {
        Schema::drop('lineas_compra');
        Schema::drop('compras');
        Schema::drop('necesidades');
        Schema::drop('productos');
    }
};
