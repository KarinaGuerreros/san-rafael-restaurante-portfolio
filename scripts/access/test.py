"""Pruebas HTTPS aisladas del módulo de acceso. Solo requiere Python, Docker y Firefox."""
from concurrent.futures import ThreadPoolExecutor
import base64
import http.cookiejar
import json
import os
from pathlib import Path
import secrets
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / 'scripts/database'))
from run import docker, sql, PROJECT, DB, ACCOUNT, groups

URL = 'https://127.0.0.1'
ADMIN = secrets.token_hex(18)
PASSWORD = secrets.token_hex(20)


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.http = urllib.request.build_opener(urllib.request.ProxyHandler({}),
            urllib.request.HTTPCookieProcessor(self.jar),
            urllib.request.HTTPSHandler(context=ssl._create_unverified_context()))
        self.csrf = ''
        self.call('GET', 'sesion')
        assert any(c.name == 'sr_restaurante_session' and c.secure and any(k.lower() == 'httponly' for k in c._rest)
                   for c in self.jar)

    def call(self, method, path, data=None, status=200, key=None, csrf=True):
        headers = {'Content-Type': 'application/json', 'Accept': 'application/json',
                   'Origin': URL, 'Sec-Fetch-Site': 'same-origin',
                   'Idempotency-Key': key or secrets.token_hex(16)}
        if csrf:
            headers['X-CSRF-TOKEN'] = self.csrf
        req = urllib.request.Request(URL+'/api/'+path, method=method, headers=headers,
                                     data=json.dumps(data).encode() if data is not None else None)
        try:
            res = self.http.open(req, timeout=10)
        except urllib.error.HTTPError as e:
            res = e
        raw = res.read()
        assert res.code == status, (method, path, status, res.code)
        assert not any(v in raw for v in [b'$2y$', PASSWORD.encode(), ADMIN.encode()])
        result = json.loads(raw)
        self.csrf = result.get('csrf', self.csrf)
        return result

    def login(self, name, password=PASSWORD, status=200):
        return self.call('POST', 'sesion', {'login': name, 'password': password}, status)

    def revoked(self):
        assert self.call('GET', 'sesion')['usuario'] is None
        self.call('POST', 'sesion/actividad', status=401)


def scenarios(cid, php):
    admin = Client()
    admin.call('GET', 'usuarios', status=401)
    admin.call('POST', 'sesion', {}, 419, csrf=False)
    admin.login('admin', PASSWORD, 401)
    assert admin.login('admin', ADMIN)['usuario']['cargo'] == 'ADMINISTRADOR'
    admin.call('POST', 'usuarios', {}, 419, csrf=False)
    admin.call('PATCH', 'usuarios/1/estado', {'activo': False}, 409)
    admin.call('PUT', 'usuarios/1', {'nombre': 'A', 'login': 'admin', 'cargo': 'CAJERO'}, 409)
    print('OK autenticación, CSRF y último administrador')
    clients = {}
    ids = {}
    for role, name, login in [('GERENTE', 'Lucía M.', 'lucia.m'), ('CAJERO', 'Elena R.', 'elena.r'),
                              ('ATENCION', 'Mateo R.', 'mateo.r'), ('COCINA', 'Cocina', 'cocina')]:
        user = dict(nombre=name, login=login, cargo=role, password=PASSWORD)
        key = secrets.token_hex(16)
        uid = admin.call('POST', 'usuarios', user, key=key)['id']
        ids[role] = uid
        assert admin.call('POST', 'usuarios', user, key=key)['id'] == uid
        admin.call('POST', 'usuarios', dict(user, nombre='Otro'), 409, key)
        client = clients[role] = Client()
        assert client.login(login)['usuario']['cargo'] == role
        for method, path in [('GET', ''), ('POST', ''), ('PUT', '/1'),
                             ('PUT', '/1/clave'), ('PATCH', '/1/estado')]:
            client.call(method, 'usuarios'+path, status=403)
    admin.call('POST', 'usuarios', dict(user, login='otra'), 422)
    admin.call('POST', 'usuarios', dict(user, cargo='CAJERO'), 422)
    admin.call('POST', 'usuarios', dict(user, cargo='OTRO'), 422)
    users = admin.call('GET', 'usuarios')['usuarios']
    assert len(users) == 5 and all(u['creado_en'] and 'password' not in u for u in users)
    assert sql(cid, "SELECT COUNT(*) FROM usuarios WHERE password LIKE '$2y$%'") == '5'
    print('OK cinco cargos, 20 denegaciones, hashes, altas, duplicados, fecha e idempotencia')
    second = Client()
    second.login('cocina')
    clients['COCINA'].revoked()
    assert second.call('GET', 'sesion')['usuario']['cargo'] == 'COCINA'
    second.call('DELETE', 'sesion')
    second.revoked()
    competing = [Client(), Client()]
    with ThreadPoolExecutor(2) as workers:
        list(workers.map(lambda client: client.login('cocina'), competing))
    active = [c for c in competing if c.call('GET', 'sesion')['usuario']]
    assert len(active) == 1
    # Simular inactividad en la sesión cifrada aislada, sin cambiar el reloj del servidor.
    docker('exec', php, 'php', '-r', r"""
        require 'vendor/autoload.php';
        $app = require 'bootstrap/app.php';
        $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
        foreach (glob(storage_path('framework/sessions/*')) as $file) {
            $store = clone app('session.store');
            $store->flush();
            $store->setId(basename($file));
            $store->start();
            if (in_array((int) $argv[1], $store->all(), true)) {
                $store->put('activity', time() - 1801);
                $store->save();
            }
        }
    """, str(ids["COCINA"]))
    active[0].revoked()
    print('OK exclusión de Cocina, accesos simultáneos, inactividad y cierre')
    path = 'usuarios/'+str(ids['GERENTE'])
    admin.call('PUT', path, dict(nombre='Lucía S.', login='lucia.s', cargo='ATENCION'))
    clients['GERENTE'].revoked()
    person = Client()
    assert person.login('lucia.s')['usuario']['cargo'] == 'ATENCION'
    admin.call('PATCH', path+'/estado', {'activo': False})
    Client().login('lucia.s', status=401)
    admin.call('PATCH', path+'/estado', {'activo': True})
    person.revoked()
    person.login('lucia.s')
    replacement = secrets.token_hex(18)
    admin.call('PUT', path+'/clave', {'password': replacement})
    person.revoked()
    person.login('lucia.s', status=401)
    person.login('lucia.s', replacement)
    admin.call('PUT', path, dict(nombre='Lucía S.', login='lucia.s', cargo='GERENTE'))
    print('OK edición, cambio de cargo, desactivación, reactivación y restablecimiento')
    return replacement


def test(stack, tmp):
    cid = stack('ps', '-q', 'mysql')
    assert docker('inspect', '--format', '{{json .HostConfig.Tmpfs}}', cid).find('/var/lib/mysql') >= 0
    # Solo en tmpfs se reinstalan las siete clases ya aprobadas, sin migraciones nuevas.
    uuid = sql(cid, 'SELECT @@server_uuid')
    password = secrets.token_hex(32)
    sql(cid, f"CREATE USER {ACCOUNT} IDENTIFIED BY '{password}'", admin=True)
    sql(cid, f'GRANT CREATE, REFERENCES ON `san\\_rafael\\_restaurante`.* TO {ACCOUNT}', admin=True)
    docker('run', '--rm', '--network', 'container:'+cid, '-i', '-e', 'LOG_CHANNEL=stderr',
           '-v', f'{ROOT}/backend:/var/www/backend:ro', '-v', f'{ROOT}/scripts/database:/check:ro',
           '--user', f'{os.getuid()}:{os.getgid()}', PROJECT+'-php:dev', 'php', '/check/migrate.php', 'up',
           data=json.dumps([password, uuid, list(groups)]))
    sql(cid, 'DROP USER '+ACCOUNT, admin=True)
    php = stack('ps', '-q', 'php')
    docker('exec', '-i', php, 'php', '-r', r"""
        require 'vendor/autoload.php';
        $app = require 'bootstrap/app.php';
        $app->make(Illuminate\Contracts\Console\Kernel::class)->bootstrap();
        app(App\Services\Users::class)->firstAdmin('Carlos R.', 'admin', stream_get_contents(STDIN));
    """, data=ADMIN)
    manager_key = scenarios(cid, php)
    from browser import browser
    browser(tmp, URL, ADMIN, PASSWORD, manager_key, ROOT / 'docs/evidencias/usuarios')
    client = Client()
    for _ in range(5):
        client.login('admin', PASSWORD, 401)
    client.login('admin', ADMIN, 429)
    print('OK límite de intentos')
    logs = stack('logs', 'php', 'nginx')
    assert ADMIN not in logs and PASSWORD not in logs and manager_key not in logs


def main():
    with tempfile.TemporaryDirectory(prefix='sr09-') as directory:
        tmp = Path(directory)
        for name in ['sessions', 'cache/data', 'cache/locks', 'views']:
            (tmp/'framework'/name).mkdir(parents=True)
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
        name = 'sr09-'+secrets.token_hex(5)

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
