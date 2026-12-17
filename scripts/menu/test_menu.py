"""Prueba integral y desechable de Carta. Nunca apunta al esquema del proyecto."""
import base64
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts/access'))
from test import ADMIN, PASSWORD, Client, URL, docker, sql, scenarios
from run import install

CATEGORIES = ['Parrillas', 'Carnes', 'Pollo', 'Pescados', 'Entradas', 'Ensaladas', 'Bebidas', 'Postres']


def upload(client, path, fields, filename, content, expected=200, key=None):
    boundary = secrets.token_hex(18)
    body = bytearray()
    for name, value in fields.items():
        header = f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'
        body.extend(header.encode())
    body.extend(f'--{boundary}\r\nContent-Disposition: form-data; name="foto"; filename="{filename}"\r\n'
                'Content-Type: image/png\r\n\r\n'.encode())
    body.extend(content)
    body.extend(f'\r\n--{boundary}--\r\n'.encode())
    req = urllib.request.Request(URL+'/api/'+path, data=bytes(body), headers={
        'Content-Type': 'multipart/form-data; boundary='+boundary, 'Accept': 'application/json',
        'X-CSRF-TOKEN': client.csrf, 'Idempotency-Key': key or secrets.token_hex(16),
    })
    try:
        response = client.http.open(req, timeout=10)
    except urllib.error.HTTPError as error:
        response = error
    assert response.code == expected, (response.code, response.read()[:300])
    return json.load(response)


def menu(cid, manager_key, folder):
    assert sql(cid, 'SELECT COUNT(*) FROM articulos') == '0'
    guest, manager, service = Client(), Client(), Client()
    guest.call('GET', 'carta', status=401)
    manager.login('lucia.s', manager_key)
    service.login('mateo.r')
    assert manager.call('GET', 'carta') == {'categorias': CATEGORIES, 'articulos': []}
    base = dict(tipo='PLATO', categoria='Parrillas', nombre='Parrilla personal', precio='42.00', disponible='1')
    manager.call('POST', 'carta', base, status=419, csrf=False)
    for invalid in [dict(categoria='Otra'), dict(categoria=None), dict(tipo='OTRO'), dict(nombre=' '),
                    dict(precio='0.001'), dict(precio='-1'), dict(precio='1000000000000'),
                    dict(precio=1.25), dict(descripcion='x'*256), dict(descripcion=8), dict(disponible=2)]:
        manager.call('POST', 'carta', {**base, **invalid}, 422)
    names = ['Parrilla personal', 'Bife a la parrilla', 'Pollo a la brasa', 'Trucha frita',
             'Papa a la huancaína', 'Ensalada del día', 'Limonada', 'Flan']
    for category, name in zip(CATEGORIES, names):
        data = dict(base, categoria=category, nombre=name)
        key = secrets.token_hex(16)
        result = manager.call('POST', 'carta', data, key=key)
        assert manager.call('POST', 'carta', data, key=key) == result
        manager.call('POST', 'carta', dict(data, precio='35.50'), 409, key)
    assert sql(cid, 'SELECT COUNT(DISTINCT categoria) FROM articulos') == '8'
    assert len(service.call('GET', 'carta')['articulos']) == 8
    print('OK ocho categorías, importes exactos, altas, validación, CSRF e idempotencia')

    path = 'carta/1'
    selection = path+'/disponible'
    state = path+'/disponibilidad'
    original = service.call('GET', selection)
    assert original['precio'] == '42.00'
    sql(cid, """
        INSERT INTO cuentas(modalidad,mozo_id) SELECT 'RECOJO',id FROM usuarios WHERE login='mateo.r';
        INSERT INTO pedidos(cuenta_id,mozo_id,estado_cocina,enviado_en,finalizado_en)
        SELECT id,mozo_id,'LISTO',NOW(6),NOW(6) FROM cuentas;
        INSERT INTO lineas_pedido(pedido_id,articulo_id,nombre,cantidad,precio_unitario)
        SELECT 1,id,nombre,1,precio FROM articulos WHERE id=1;
    """)
    before = sql(cid, 'SELECT * FROM lineas_pedido')
    data = dict(base, precio='999999999999.99', nombre='Parrilla especial', revision=original['revision'])
    manager.call('POST', path, data)
    assert service.call('GET', selection)['precio'] == data['precio']
    manager.call('POST', path, data, 409)
    assert original['descripcion'] is None
    data.pop('revision')
    fields = 'SELECT id,tipo,categoria,nombre,foto,precio,disponible FROM articulos WHERE id=1'
    preserved = sql(cid, fields)
    for value in ['ñ'*255, '', 'Con papas', None, 'Con ensalada']:
        manager.call('POST', path, dict(data, descripcion=value))
        assert service.call('GET', selection)['descripcion'] == (value or None)
        assert sql(cid, fields) == preserved
    manager.call('POST', path, dict(data, descripcion='ñ'*256), 422)
    manager.call('POST', path, data)
    assert service.call('GET', selection)['descripcion'] == 'Con ensalada'
    print('OK descripción opcional, NULL, vacío, omisión, 255 caracteres, rechazo de 256 y conservación')
    manager.call('PATCH', state, dict(disponible=False))
    service.call('GET', selection, status=409)
    assert not next(x for x in service.call('GET', 'carta')['articulos'] if x['id'] == 1)['disponible']
    manager.call('PATCH', state, dict(disponible=True))
    assert service.call('GET', selection)['disponible']
    assert sql(cid, 'SELECT * FROM lineas_pedido') == before
    print('OK cambio inmediato, revisión obsoleta, rechazo de agotado, reactivación e histórico')
    extra = dict(nombre='Papas adicionales', tipo='ADICIONAL', disponible=True, precio='4.50', descripcion='Porción individual')
    eid = manager.call('POST', 'carta', extra)['id']
    extra_path = f'carta/{eid}'
    assert service.call('GET', extra_path+'/disponible')['descripcion'] == 'Porción individual'
    manager.call('POST', extra_path, dict(extra, nombre='Porción de papas', precio='5.50', descripcion='Papas doradas'))
    assert service.call('GET', extra_path+'/disponible')['descripcion'] == 'Papas doradas'
    assert service.call('GET', extra_path+'/disponible')['precio'] == '5.50'
    manager.call('PATCH', extra_path+'/disponibilidad', dict(disponible=False))
    service.call('GET', extra_path+'/disponible', status=409)
    manager.call('PATCH', extra_path+'/disponibilidad', dict(disponible=True))
    assert sql(cid, "SELECT COUNT(*) FROM articulos WHERE tipo='ADICIONAL' AND categoria IS NULL") == '1'
    manager.call('POST', extra_path, base, 409)
    print('OK adicional independiente, edición, precio y activación')

    jpeg = (ROOT/'frontend/public/logo-san-rafael.jpg').read_bytes()
    png = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
    for filename, raw in [('falsa.jpg', b'no es una imagen'), ('x.svg', b'<svg/>'),
                          ('x.php', png), ('grande.png', png+bytes(901*1024))]:
        upload(manager, path, base, filename, raw, 422)
    key = secrets.token_hex(16)
    upload(manager, path, base, 'foto.jpg', jpeg, key=key)
    upload(manager, path, base, 'foto.jpg', jpeg, key=key)
    previous = list(folder.iterdir())
    assert len(previous) == 1 and previous[0].name != 'foto.jpg'
    url = service.call('GET', selection)['foto']
    assert service.http.open(URL+url).read() == jpeg
    guest.call('GET', path+'/foto', status=401)
    for name, secret in [('admin', ADMIN), ('elena.r', PASSWORD), ('cocina', PASSWORD), ('mateo.r', PASSWORD)]:
        other = Client()
        other.login(name, secret)
        if name != 'mateo.r':
            for resource in ['carta', selection, path+'/foto']:
                other.call('GET', resource, status=403)
        other.call('POST', 'carta', base, 403)
        other.call('POST', path, base, 403)
        other.call('PATCH', state, dict(disponible=False), 403)
        upload(other, path, base, 'foto.png', png, 403)
    upload(manager, path, base, 'foto.png', png)
    changed = service.call('GET', selection)['foto']
    assert changed != url and not previous[0].exists() and len(list(folder.iterdir())) == 1
    image = manager.http.open(URL+changed)
    assert image.headers['Content-Type'] == 'image/png' and image.read() == png
    manager.call('POST', path, dict(base, retirar_foto=True))
    assert not list(folder.iterdir())
    service.call('GET', path+'/foto', status=404)
    assert sql(cid, 'SELECT * FROM lineas_pedido') == before
    assert sql(cid, 'SELECT COUNT(*) FROM salidas') == '0'
    print('OK imágenes privadas, límites, permisos, reemplazo, retiro y ausencia de salidas')
    for name, price in [('Parrilla para dos', '78.00'), ('Anticuchos', '26.00'),
                        ('Chorizo a la parrilla', '24.00'), ('Mollejas', '28.00')]:
        manager.call('POST', 'carta', dict(base, nombre=name, precio=price, disponible=name != 'Mollejas'))


def test(stack, tmp):
    cid = stack('ps', '-q', 'mysql')
    assert docker('inspect', '--format', '{{json .HostConfig.Tmpfs}}', cid).find('/var/lib/mysql') >= 0
    install(cid, sql(cid, 'SELECT @@server_uuid'))
    php = stack('ps', '-q', 'php')
    docker('exec', '-i', php, 'php', '-r', r"""
        require 'vendor/autoload.php';
        $app = require 'bootstrap/app.php';
        $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
        app(App\Services\Users::class)->firstAdmin('Carlos R.', 'admin', stream_get_contents(STDIN));
    """, data=ADMIN)
    manager_key = scenarios(cid, php)
    menu(cid, manager_key, tmp/'private'/'carta')
    from browser import browser as access_browser
    access_browser(tmp, URL, ADMIN, PASSWORD, manager_key, tmp/'usuarios')
    from menu_browser import browser
    browser(tmp, URL, manager_key, PASSWORD, ROOT/'docs/evidencias/carta')
    client = Client()
    for _ in range(5):
        client.login('admin', PASSWORD, 401)
    client.login('admin', ADMIN, 429)
    print('OK límite de intentos')
    logs = stack('logs', 'php', 'nginx')
    assert ADMIN not in logs and PASSWORD not in logs and manager_key not in logs


def main():
    with tempfile.TemporaryDirectory(prefix='sr10-') as directory:
        tmp = Path(directory)
        for name in ['sessions', 'cache/data', 'cache/locks', 'views']:
            (tmp/'framework'/name).mkdir(parents=True)
        (tmp/'private'/'carta').mkdir(parents=True)
        override = tmp/'test.yaml'
        override.write_text(f"""
services:
  mysql:
    healthcheck: {{interval: 1s}}
    volumes: !override
      - ./docker/mysql/local.cnf:/etc/mysql/conf.d/local.cnf:ro
      - ./docker/mysql/10-permisos.sh:/docker-entrypoint-initdb.d/10-permisos.sh:ro
    tmpfs: [/var/lib/mysql]
  php:
    healthcheck: {{interval: 1s}}
    volumes: !override
      - ./backend:/var/www/backend:ro
      - {tmp}/framework:/var/www/backend/storage/framework
      - {tmp}/private:/var/www/backend/storage/app/private
    environment:
      BCRYPT_ROUNDS: 4
  nginx:
    healthcheck: {{interval: 1s}}
    depends_on: !override
      php: {{condition: service_healthy}}
    volumes: !override
      - ./.local/tls:/etc/nginx/tls:ro
""")
        env = dict(os.environ, LAN_IP='127.0.0.1', LOCAL_UID=str(os.getuid()), LOCAL_GID=str(os.getgid()),
                   APP_KEY='base64:'+base64.b64encode(os.urandom(32)).decode(),
                   DB_PASSWORD=secrets.token_hex(32), MYSQL_ROOT_PASSWORD=secrets.token_hex(32),
                   REVERB_APP_ID=secrets.token_hex(8), REVERB_APP_KEY=secrets.token_hex(16),
                   REVERB_APP_SECRET=secrets.token_hex(32))
        name = 'sr10-'+secrets.token_hex(5)

        def stack(*args):
            return docker('compose', '--env-file', '/dev/null', '-f', 'compose.yaml', '-f', str(override),
                          '-p', name, *args, env=env)
        try:
            stack('up', '-d', '--wait', '--wait-timeout', '100', '--no-build', 'nginx')
            try:
                test(stack, tmp)
            except Exception:
                for line in stack('logs', 'php').splitlines():
                    if '.ERROR:' in line:
                        print(line.split('{')[0][:150])
                raise
        finally:
            stack('down', '-v', '--timeout', '3')


if __name__ == '__main__':
    main()
