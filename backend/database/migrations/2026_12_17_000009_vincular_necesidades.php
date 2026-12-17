<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Support\Facades\DB;

return new class extends Migration
{
    public function up(): void
    {
        if (!$this->installed()) {
            DB::statement('ALTER TABLE lineas_compra
                ADD COLUMN necesidad_id BIGINT UNSIGNED NULL DEFAULT NULL,
                ADD UNIQUE INDEX uq_lineas_compra_01 (necesidad_id),
                ADD CONSTRAINT fk_lineas_compra_03 FOREIGN KEY (necesidad_id) REFERENCES necesidades(id)');
        }
    }

    public function down(): void
    {
        if ($this->installed()) {
            if (DB::table('lineas_compra')->whereNotNull('necesidad_id')->exists()) {
                throw new RuntimeException('Hay vínculos de compra que se perderían.');
            }
            DB::statement('ALTER TABLE lineas_compra DROP FOREIGN KEY fk_lineas_compra_03,
                DROP INDEX uq_lineas_compra_01, DROP COLUMN necesidad_id');
        }
    }

    private function installed(): bool
    {
        $state = DB::selectOne("SELECT
            (SELECT COUNT(*) FROM information_schema.columns WHERE table_schema=DATABASE()
              AND table_name='lineas_compra' AND column_name='necesidad_id'
              AND column_type='bigint unsigned' AND is_nullable='YES' AND column_default IS NULL
              AND extra='' AND ordinal_position=8) AS col_ok,
            (SELECT GROUP_CONCAT(column_name ORDER BY seq_in_index) FROM information_schema.statistics
              WHERE table_schema=DATABASE() AND table_name='lineas_compra'
              AND index_name='uq_lineas_compra_01' AND non_unique=0) AS unique_col,
            (SELECT COUNT(*) FROM information_schema.key_column_usage WHERE table_schema=DATABASE()
              AND table_name='lineas_compra' AND constraint_name='fk_lineas_compra_03'
              AND column_name='necesidad_id' AND referenced_table_schema=DATABASE()
              AND referenced_table_name='necesidades' AND referenced_column_name='id') AS fk_ok");
        if (!$state->col_ok && !$state->unique_col && !$state->fk_ok) {
            return false;
        }
        if (!$state->col_ok || $state->unique_col !== 'necesidad_id' || !$state->fk_ok) {
            throw new RuntimeException('Relación de necesidades incompleta.');
        }
        return true;
    }
};
