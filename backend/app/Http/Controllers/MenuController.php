<?php

namespace App\Http\Controllers;

use App\Services\Menu;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Storage;
use Symfony\Component\HttpFoundation\StreamedResponse;

final class MenuController
{
    public function __construct(private Menu $menu) {}

    private function authorizeRead(Request $request): void
    {
        abort_unless(in_array($request->user()->cargo, ['GERENTE', 'ATENCION'], true), 403);
    }

    public function index(Request $request): array
    {
        $this->authorizeRead($request);
        return $this->menu->listing();
    }

    public function available(Request $request, int $id): array
    {
        $this->authorizeRead($request);
        return $this->menu->available($id);
    }

    public function photo(Request $request, int $id): StreamedResponse
    {
        $this->authorizeRead($request);
        $path = DB::table('articulos')->where('id', $id)->value('foto');
        $disk = Storage::disk('local');
        abort_unless($this->menu->validPath($path) && $disk->exists($path), 404);
        return $disk->response($path, null, ['Content-Security-Policy' => "default-src 'none'; sandbox"]);
    }

    public function save(Request $request, ?int $id = null): array
    {
        // El formulario multipart envía CRLF. Contar cada salto igual que en el textarea.
        $description = $request->input('descripcion');
        if (is_string($description)) {
            $request->merge(['descripcion' => str_replace(["\r\n", "\r"], "\n", $description)]);
        }
        return $this->menu->save($request, $id);
    }

    public function status(Request $request, int $id): array
    {
        return $this->menu->save($request, $id, true);
    }
}
