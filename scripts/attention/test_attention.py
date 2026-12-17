"""Escenarios HTTPS y WSS sobre una estructura v1.2 sin filas en tmpfs."""
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import os
import re
from pathlib import Path
import secrets
import socket
import ssl
import sys
import tempfile

from tables import populate
from run import docker, instance, sql, verify, DB, PROJECT, ROOT

sys.path.insert(0, str(ROOT/'scripts/menu'))
from test_menu import menu, scenarios, Client, ADMIN, PASSWORD, URL


def subscription(key, cook):
    ws = ssl._create_unverified_context().wrap_socket(socket.create_connection(('127.0.0.1', 443), 5))
    nonce = base64.b64encode(os.urandom(16)).decode()
    ws.sendall((f'GET /app/{key}?protocol=7 HTTP/1.1\r\nHost: 127.0.0.1\r\nOrigin: {URL}\r\n'
                f'Connection: Upgrade\r\nUpgrade: websocket\r\nSec-WebSocket-Key: {nonce}\r\n'
                'Sec-WebSocket-Version: 13\r\n\r\n').encode())
    stream = ws.makefile('rb')
    assert b' 101 ' in stream.readline()
    while stream.readline() not in (b'\r\n', b''):
        pass

    def receive():
        first, size = stream.read(2)
        assert first == 129
        if size == 126:
            size = int.from_bytes(stream.read(2), 'big')
        return json.loads(stream.read(size))

    channel = 'private-cocina'
    sid = json.loads(receive()['data'])['socket_id']
    auth = cook.call('POST', 'canales/cocina', dict(channel_name=channel, socket_id=sid))
    data = json.dumps(dict(event='pusher:subscribe', data=dict(channel=channel, auth=auth['auth']))).encode()
    mask = os.urandom(4)
    ws.sendall(bytes([129, 254])+len(data).to_bytes(2, 'big')+mask+
               bytes(b ^ mask[i % 4] for i, b in enumerate(data)))
    assert receive()['event'] == 'pusher_internal:subscription_succeeded'

    def event(order, expected='pedido.enviado'):
        msg = receive()
        assert msg['channel'] == channel and msg['event'] == expected
        assert json.loads(msg['data']) == {'pedido_id': order}
    return ws, event


def exercise(cid, manager_key, key):
    def login(name, password=PASSWORD):
        client = Client()
        client.login(name, password)
        return client

    admin = login('admin', ADMIN)
    admin.call('POST', 'usuarios', dict(nombre='Ana P.', login='ana.p', cargo='ATENCION', password=PASSWORD))
    cook = login('cocina')
    base = 'atencion/'
    path = base+'pedidos'
    Client().call('GET', 'atencion', status=401)
    for user in [admin, cook, login('lucia.s', manager_key), login('elena.r')]:
        user.call('GET', 'atencion', status=403)
        user.call('POST', base+'mesas/1/abrir', {}, 403)
        user.call('POST', path, {}, 403)
    first, second = login('mateo.r'), login('ana.p')
    first.call('POST', 'canales/cocina', {}, 403)
    cook.call('POST', 'canales/cocina', dict(channel_name='private-otro', socket_id='1.2'), 422)
    room = first.call('GET', 'atencion')
    assert len(room['mesas']) == 10 and all(t['estado'] == 'DISPONIBLE' for t in room['mesas'])
    existing = {a['id'] for a in room['cuentas']}  # Histórico sintético de la regresión de Carta.
    def opening(n):
        return base+'mesas/'+str(room['mesas'][n-1]['id'])+'/abrir'

    def compete(client):
        try:
            client.call('POST', opening(5), {})
            return True
        except AssertionError as error:
            assert error.args[0][-1] == 409, error
            return False
    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(compete, [first, second])) == 1
    token = secrets.token_hex(16)
    account = first.call('POST', opening(2), {}, key=token)['id']
    assert first.call('POST', opening(2), {}, key=token)['id'] == account
    first.call('POST', opening(3), {}, 409, token)
    second.call('POST', opening(2), {}, 409)
    assert second.call('GET', 'atencion')['mesas'][1]['cuenta_id'] is None
    assert first.call('POST', base+'verificar', {}, key=token)['resultado']['resultado_id'] == account
    assert second.call('POST', base+'verificar', {}, key=token)['resultado'] is None
    second.call('POST', opening(3), {})
    assert sql(cid, 'SELECT COUNT(*) FROM cuentas WHERE mesa_activa=2') == '1'
    print('OK permisos, carrera de apertura, asignación, aislamiento e idempotencia')

    def line(i):
        item = first.call('GET', f'carta/{i}/disponible')
        return dict(articulo_id=i, cantidad=2, revision=item['revision'])

    body = dict(cuenta_id=account, observacion='Sin sal', lineas=[line(1), line(9)])
    second.call('POST', path, body, 403)
    for invalid in [dict(precio='1'), dict(lineas=[]), dict(observacion='x'*256),
                    dict(lineas=[dict(line(1), cantidad=0)]), dict(lineas=[dict(line(1), precio=1)])]:
        first.call('POST', path, {**body, **invalid}, 422)
    k = secrets.token_hex(16)
    order = first.call('POST', path, body, key=k)['id']
    assert first.call('POST', path, body, key=k)['id'] == order
    resource = f'{path}/{order}'
    edit = dict(version=1, observacion='Sin ají', lineas=body['lineas'])
    second.call('PUT', resource, edit, 403)
    first.call('PUT', resource, edit)
    first.call('PUT', resource, edit, 409)
    send = resource+'/enviar'
    first.call('POST', send, dict(version=1), 409)
    second.call('POST', send, dict(version=2), 403)
    ws, event = subscription(key, cook)
    sql(cid, 'UPDATE articulos SET disponible=0 WHERE id=1')
    first.call('POST', path, body, 409)
    first.call('POST', send, dict(version=2), 409)
    sql(cid, 'UPDATE articulos SET disponible=1,precio=43 WHERE id=1')
    first.call('POST', send, dict(version=2), 409)
    assert sql(cid, f'SELECT enviado_en IS NULL FROM pedidos WHERE id={order}') == '1'
    edit.update(version=2, lineas=[line(1), line(9)])
    first.call('PUT', resource, edit)
    retry = secrets.token_hex(16)
    def submit(client):
        return client.call('POST', send, dict(version=3), key=retry)['id']
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(submit, [first, login('mateo.r')])) == [order, order]
    event(order)
    first.call('PUT', resource, dict(edit, version=4), 409)
    first.call('POST', send, dict(version=4), 409)
    sql(cid, "UPDATE articulos SET precio=44,nombre='Parrilla de la casa' WHERE id=1")
    assert sql(cid, f'SELECT nombre,precio_unitario FROM lineas_pedido WHERE pedido_id={order} AND articulo_id=1') == 'Parrilla personal\t43.00'
    assert sql(cid, f'SELECT COUNT(*) FROM lineas_pedido WHERE pedido_id={order}') == '2'
    print('OK borrador, versión, agotado, revisión, adicional, envío concurrente, histórico y bloqueo')

    first.call('POST', path, dict(modalidad='DELIVERY', lineas=[line(2)]), 422)
    delivery = dict(modalidad='DELIVERY', nombre_entrega='Rosa M.', direccion='Dirección sintética', telefono='0000000')
    for target in [dict(cuenta_id=account), dict(modalidad='RECOJO'), delivery]:
        new = first.call('POST', path, dict(target, lineas=[line(2)]))['id']
        first.call('POST', f'{path}/{new}/enviar', dict(version=1))
        event(new)
    ws.close()
    accounts = [a for a in first.call('GET', 'atencion')['cuentas'] if a['id'] not in existing]
    assert len(next(a for a in accounts if a['id'] == account)['pedidos']) == 2
    assert sum(a['mesa_id'] is None for a in accounts) == 2
    assert all(next(a for a in accounts if a['modalidad']=='DELIVERY')[k]==v for k,v in delivery.items())
    print('OK varios pedidos, recojo, delivery, cuatro eventos privados sin datos personales ni duplicados')


def test(stack, tmp, key):
    cid = stack('ps', '-q', 'mysql')
    assert docker('inspect', '--format', '{{json .HostConfig.Tmpfs}}', cid).find('/var/lib/mysql') >= 0
    source = docker('compose', '-p', PROJECT, 'ps', '-q', 'mysql')
    instance(source, False)
    verify(source)
    assert cid != source and not sql(cid, 'SHOW TABLES')
    ddl = docker('exec', source, 'sh', '-ec', 'MYSQL_PWD="$MYSQL_PASSWORD" mysqldump -usr_app '
                 '--no-data --skip-triggers --skip-lock-tables --no-tablespaces --skip-add-drop-table '
                 '--set-gtid-purged=OFF '+DB)
    sql(cid, re.sub(r' AUTO_INCREMENT=[0-9]+', '', ddl), admin=True)
    populate(cid)
    populate(cid)
    php = stack('ps', '-q', 'php')
    docker('exec', '-i', php, 'php', '-r', r"""
        require 'vendor/autoload.php';
        $app = require 'bootstrap/app.php';
        $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
        app(App\Services\Users::class)->firstAdmin('Carlos R.', 'admin', stream_get_contents(STDIN));
    """, data=ADMIN)
    manager_key = scenarios(cid, php)
    menu(cid, manager_key, tmp/'private'/'carta')
    exercise(cid, manager_key, key)
    if not os.environ.get('API_ONLY'):
        from browser import browser as users_browser
        from tablet import browser
        users_browser(tmp, URL, ADMIN, PASSWORD, manager_key, tmp/'users')
        browser(tmp, URL, manager_key, PASSWORD, ROOT/'docs/evidencias/atencion')
        from menu_browser import browser as menu_browser
        sql(cid, "UPDATE articulos SET nombre='Parrilla personal',precio=42 WHERE id=1")
        menu_browser(tmp, URL, manager_key, PASSWORD, tmp/'menu')

    # Solo se detiene el proceso efímero del proyecto de prueba.
    stack('stop', 'reverb')
    waiter = Client()
    waiter.login('mateo.r')
    item = waiter.call('GET', 'carta/1/disponible')
    order = waiter.call('POST', 'atencion/pedidos', dict(modalidad='RECOJO', lineas=[
        dict(articulo_id=1, cantidad=1, revision=item['revision'])]))['id']
    waiter.call('POST', f'atencion/pedidos/{order}/enviar', dict(version=1))
    assert sql(cid, f'SELECT estado_cocina FROM pedidos WHERE id={order}') == 'EN_PREPARACION'
    print('OK pedido confirmado incluso sin Reverb')
    logs = stack('logs', 'php', 'nginx')
    assert ADMIN not in logs and PASSWORD not in logs and manager_key not in logs


def main():
    with tempfile.TemporaryDirectory(prefix='sr12-') as directory:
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
  reverb:
    healthcheck: {{interval: 1s}}
    volumes: !override
      - ./backend:/var/www/backend:ro
      - {tmp}/framework:/var/www/backend/storage/framework
  nginx:
    healthcheck: {{interval: 1s}}
    volumes: !override
      - ./.local/tls:/etc/nginx/tls:ro
""")
        env = dict(os.environ, LAN_IP='127.0.0.1', LOCAL_UID=str(os.getuid()), LOCAL_GID=str(os.getgid()),
                   APP_KEY='base64:'+base64.b64encode(os.urandom(32)).decode(),
                   DB_PASSWORD=secrets.token_hex(32), MYSQL_ROOT_PASSWORD=secrets.token_hex(32),
                   REVERB_APP_ID=secrets.token_hex(8), REVERB_APP_KEY=secrets.token_hex(16),
                   REVERB_APP_SECRET=secrets.token_hex(32))
        name = 'sr12-'+secrets.token_hex(5)

        def stack(*args):
            return docker('compose', '--env-file', '/dev/null', '-f', 'compose.yaml', '-f', str(override),
                          '-p', name, *args, env=env)
        try:
            stack('up', '-d', '--wait', '--wait-timeout', '100', '--no-build', 'nginx')
            try:
                test(stack, tmp, env['REVERB_APP_KEY'])
            except Exception:
                for line in stack('logs', 'php').splitlines():
                    if '.ERROR:' in line:
                        print(line.split('{')[0][:150])
                raise
        finally:
            stack('down', '-v', '--timeout', '3')


if __name__ == '__main__':
    main()
