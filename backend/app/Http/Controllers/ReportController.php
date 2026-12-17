<?php

namespace App\Http\Controllers;

use App\Services\Reports;
use App\Services\ReportExport;
use Illuminate\Http\Request;
use Illuminate\Http\Response;

final class ReportController
{
    public function __invoke(Request $request, Reports $reports, ReportExport $export, string $tipo, ?string $formato = null): array|Response
    {
        $role = $request->user()->cargo;
        abort_unless($role === 'ADMINISTRADOR' || ($role === 'GERENTE' &&
            in_array($tipo, ['ventas','compras','ingresos'], true)), 403);
        abort_unless(isset(Reports::TITLES[$tipo]), 404);
        $rules = [
            'desde' => 'required_with:hasta|date_format:Y-m-d|after_or_equal:1000-01-01',
            'hasta' => 'required_with:desde|date_format:Y-m-d|after_or_equal:desde|before:9999-12-31',
            'comparar' => 'sometimes|in:semanal,mensual',
        ];
        if ($tipo === 'compras') {
            $rules['proveedor'] = 'nullable|string|max:160';
        }
        abort_if(array_diff(array_keys($request->query()), array_keys($rules)), 422);
        $data = $reports->build($tipo, $request->validate($rules));
        if (!$formato) {
            return $data;
        }
        $excel = $formato === 'xlsx';
        $content = $excel ? $export->excel($data) : $export->pdf($data);
        return response($content, 200, [
            'Content-Type' => $excel ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet' : 'application/pdf',
            'Content-Disposition' => "attachment; filename=san-rafael-$tipo.$formato",
            'X-Content-Type-Options' => 'nosniff',
        ]);
    }
}
