<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        DB::statement(<<<'SQL'
            CREATE TABLE usuarios (
                `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
                `nombre` VARCHAR(120) NOT NULL,
                `login` VARCHAR(80) NOT NULL,
                `password` VARCHAR(255) COLLATE utf8mb4_0900_bin NOT NULL,
                `cargo` VARCHAR(16) COLLATE utf8mb4_0900_bin NOT NULL,
                `activo` TINYINT UNSIGNED NOT NULL DEFAULT 1,
                `marca_cocina` TINYINT UNSIGNED GENERATED ALWAYS AS (IF(cargo = 'COCINA', 1, NULL)) VIRTUAL,
                PRIMARY KEY (id),
                UNIQUE KEY uq_usuarios_01 (login),
                UNIQUE KEY uq_usuarios_02 (marca_cocina),
                CONSTRAINT ck_usuarios_01 CHECK (CHAR_LENGTH(TRIM(nombre)) > 0),
                CONSTRAINT ck_usuarios_02 CHECK (CHAR_LENGTH(TRIM(login)) > 0),
                CONSTRAINT ck_usuarios_03 CHECK (CHAR_LENGTH(TRIM(password)) > 0),
                CONSTRAINT ck_usuarios_04 CHECK (cargo IN ('ADMINISTRADOR','GERENTE','CAJERO','ATENCION','COCINA')),
                CONSTRAINT ck_usuarios_05 CHECK (activo IN (0,1))
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);

        DB::statement(<<<'SQL'
            CREATE TABLE solicitudes (
                `clave` BINARY(16) NOT NULL,
                `actor_id` BIGINT UNSIGNED NOT NULL,
                `operacion` VARCHAR(64) NOT NULL,
                `huella` BINARY(32) NOT NULL,
                `resultado_id` BIGINT UNSIGNED NULL DEFAULT NULL,
                `registrada_en` DATETIME(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6),
                PRIMARY KEY (clave),
                KEY ix_solicitudes_01 (actor_id),
                CONSTRAINT fk_solicitudes_01 FOREIGN KEY (actor_id) REFERENCES usuarios (id),
                CONSTRAINT ck_solicitudes_01 CHECK (CHAR_LENGTH(TRIM(operacion)) > 0)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci
            SQL);
    }

    public function down(): void
    {
        Schema::drop('solicitudes');
        Schema::drop('usuarios');
    }
};
