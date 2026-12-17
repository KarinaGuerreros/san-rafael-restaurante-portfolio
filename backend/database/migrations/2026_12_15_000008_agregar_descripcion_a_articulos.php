<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;

return new class extends Migration
{
    public function up(): void
    {
        // Una segunda ejecución solo es válida si la columna coincide exactamente.
        if (!$this->installed()) {
            DB::statement('ALTER TABLE articulos ADD COLUMN descripcion VARCHAR(255) NULL DEFAULT NULL, ALGORITHM=INSTANT');
        }
    }

    public function down(): void
    {
        if ($this->installed()) {
            DB::statement('ALTER TABLE articulos DROP COLUMN descripcion, ALGORITHM=INSTANT');
        }
    }

    private function installed(): bool
    {
        $column = DB::selectOne("SELECT COLUMN_TYPE AS kind, IS_NULLABLE AS optional,
            COLUMN_DEFAULT AS initial_value, EXTRA AS attributes, COLLATION_NAME AS collation_name,
            ORDINAL_POSITION AS position_no
            FROM information_schema.columns WHERE table_schema=DATABASE()
            AND table_name='articulos' AND column_name='descripcion'");
        if (!$column) {
            return false;
        }
        if ($column->kind !== 'varchar(255)' || $column->optional !== 'YES'
            || $column->initial_value !== null || $column->attributes !== ''
            || $column->collation_name !== 'utf8mb4_0900_ai_ci' || $column->position_no != 8) {
            throw new RuntimeException('La definición de articulos.descripcion no coincide con v1.2.');
        }
        return true;
    }
};
