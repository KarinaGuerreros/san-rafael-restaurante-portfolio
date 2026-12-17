<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        DB::statement(<<<'SQL'
            CREATE TABLE articulos (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `tipo` VARCHAR(10) COLLATE utf8mb4_0900_bin NOT NULL,
                `categoria` VARCHAR(12) COLLATE utf8mb4_0900_bin NULL DEFAULT NULL,
                `nombre` VARCHAR(120) NOT NULL,
                `foto` VARCHAR(512) COLLATE utf8mb4_0900_bin NULL DEFAULT NULL,
                `precio` DECIMAL(14,2) NOT NULL,
                `disponible` TINYINT UNSIGNED NOT NULL DEFAULT 1,
                PRIMARY KEY (id),
                KEY ix_articulos_01 (categoria, disponible),
                CONSTRAINT ck_articulos_01 CHECK (CHAR_LENGTH(TRIM(nombre)) > 0),
                CONSTRAINT ck_articulos_02 CHECK (foto IS NULL OR CHAR_LENGTH(TRIM(foto)) > 0),
                CONSTRAINT ck_articulos_03 CHECK (tipo IN ('PLATO','ADICIONAL')),
                CONSTRAINT ck_articulos_04 CHECK (
                    categoria IS NULL OR categoria IN ('Parrillas','Carnes','Pollo','Pescados','Entradas','Ensaladas','Bebidas','Postres')
                ),
                CONSTRAINT ck_articulos_05 CHECK (precio >= 0),
                CONSTRAINT ck_articulos_06 CHECK (disponible IN (0,1)),
                CONSTRAINT ck_articulos_07 CHECK (tipo <> 'PLATO' OR categoria IS NOT NULL)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE mesas (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `numero` TINYINT UNSIGNED NOT NULL,
                PRIMARY KEY (id),
                UNIQUE KEY uq_mesas_01 (numero),
                CONSTRAINT ck_mesas_01 CHECK (numero BETWEEN 1 AND 10)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);
    }

    public function down(): void
    {
        Schema::drop('mesas');
        Schema::drop('articulos');
    }
};
