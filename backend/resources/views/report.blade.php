<!doctype html>
<html lang="es"><head><meta charset="utf-8"><title>{{ $report['titulo'] }}</title>
<style>
@page { margin: 28pt }
body { font: 9pt "DejaVu Sans", sans-serif; color: #38251e }
h1 { font-size: 17pt; margin: 0 0 5pt }
h2 { font-size: 11pt; color: #803c22; page-break-after: avoid }
table { border-collapse: collapse; width: 100%; table-layout: fixed; margin-bottom: 12pt }
th,td { text-align: left; padding: 5pt; border-bottom: 1px solid #e6dac7; overflow-wrap: anywhere; word-wrap: break-word }
th { background: #38251e; color: white }
tr:nth-child(even) { background: #f7f3ea }
</style></head><body>
<h1>San Rafael Restaurante · {{ $report['titulo'] }}</h1>
<b>{{ $subtitle }}</b>
<p>{{ $report['nota'] }}</p>
@if ($report['totales'])
<table><tr>@foreach ($report['totales'] as $key => $value)<th>{{ $key }}</th>@endforeach</tr>
<tr>@foreach ($report['totales'] as $value)<td>{{ $value }}</td>@endforeach</tr></table>
@endif
@foreach ($report['secciones'] as $section)
@if ($section['filas'])
<h2>{{ $section['titulo'] }}</h2>
<table><thead><tr>@foreach ($section['columnas'] as $label)<th>{{ $label }}</th>@endforeach</tr></thead>
<tbody>@foreach ($section['filas'] as $row)
<tr>@foreach ($row as $value)<td>{{ $value }}</td>@endforeach</tr>
@endforeach</tbody></table>
@endif
@endforeach
@if (!array_filter(array_column($report['secciones'], 'filas')))<p>No hay operaciones en este intervalo.</p>@endif
</body></html>
