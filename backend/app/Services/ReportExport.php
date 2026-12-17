<?php

namespace App\Services;

use Dompdf\Dompdf;
use Shuchkin\SimpleXLSXGen;

final class ReportExport
{
    private function subtitle(array $data): string
    {
        return $data['periodo'].($data['proveedor'] === '' ? '' : ' · Proveedor · '.$data['proveedor']);
    }

    // Las columnas de texto son literales, incluso códigos con ceros o etiquetas de fórmula.
    private function cell(mixed $value, bool $numeric): string
    {
        $text = preg_replace('/[\x00-\x08\x0B\x0C\x0E-\x1F]/', '', (string) $value);
        return $numeric && preg_match('/^-?\d+(\.\d+)?$/D', $text) && strlen(str_replace('.', '', $text)) <= 15
            ? $text : SimpleXLSXGen::raw($text);
    }

    public function excel(array $data): string
    {
        $rows = [['<b>SAN RAFAEL · '.$data['titulo'].'</b>'], [$this->cell($this->subtitle($data), false)],
            [$data['nota']], []];
        foreach ($data['totales'] as $name => $value) {
            $rows[] = [$name, $this->cell($value, true)];
        }
        foreach ($data['secciones'] as $section) {
            $rows[] = [];
            $rows[] = ['<b>'.$section['titulo'].'</b>'];
            $rows[] = array_map(fn ($label) => '<style bgcolor="#38251E" color="#FFFFFF"><b>'.$label.'</b></style>', $section['columnas']);
            foreach ($section['filas'] as $line) {
                $cells = [];
                foreach ($line as $i => $value) {
                    $cells[] = $this->cell($value, in_array($i, $section['numeros'], true));
                }
                $rows[] = $cells;
            }
        }
        if (!array_filter(array_column($data['secciones'], 'filas'))) {
            $rows[] = ['No hay operaciones en este intervalo.'];
        }
        $book = SimpleXLSXGen::fromArray($rows, 'San Rafael')->freezePanes('A3');
        for ($i = 1; $i <= 9; $i++) {
            $book->setColWidth($i, $i === 1 ? 38 : 26);
        }
        return (string) $book;
    }

    public function pdf(array $data): string
    {
        $pdf = new Dompdf(['isRemoteEnabled' => false, 'isPhpEnabled' => false, 'isJavascriptEnabled' => false,
            'fontCache' => sys_get_temp_dir()]);
        $pdf->setPaper('A4', 'landscape');
        $pdf->loadHtml(view('report', ['report' => $data, 'subtitle' => $this->subtitle($data)])->render(), 'UTF-8');
        $pdf->render();
        return $pdf->output();
    }
}
