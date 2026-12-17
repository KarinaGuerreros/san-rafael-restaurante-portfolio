"""Prueba de infraestructura del esquema v1.1. No escribe datos de negocio."""
import base64
import http.client
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess

os.chdir(Path(__file__).resolve().parents[1])
env = dict(line.split('=', 1) for line in Path('.env').read_text().splitlines()
           if '=' in line and not line.startswith('#'))
host = env['LAN_IP']
tls = ssl.create_default_context(cafile='.local/tls/server.crt')


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def get(path):
    with_connection = http.client.HTTPSConnection(host, context=tls, timeout=8)
    with_connection.request('GET', path)
    response = with_connection.getresponse()
    require(response.status == 200, f'{path} HTTP {response.status}')
    body = response.read()
    with_connection.close()
    return body, response.headers


html, _ = get('/')
get(re.search(rb'src="(/assets/[^"]+\.js)"', html)[1].decode())
logo, _ = get('/logo-san-rafael.jpg')
require(logo == Path('docs/ux-ui/assets/image_6654a5eb.jpg').read_bytes(), 'Logo distinto')
get('/up')
body, headers = get('/api/status')
require(json.loads(body)['status'] == 'ok', 'Laravel')
cookies = headers.get_all('Set-Cookie', [])
require(any('XSRF-TOKEN=' in c for c in cookies), 'Cookie CSRF')
require(any(all(v in c.lower() for v in ('sr_restaurante_session=', 'secure', 'httponly',
                                         'samesite=lax')) for c in cookies), 'Sesión')
print('HTTPS, React compilado, logo, Laravel y cookies correctos', flush=True)


def receive(stream):
    first = stream.read(2)
    require(len(first) == 2 and first[0] == 129, 'Trama WebSocket inesperada')
    size = first[1]
    if size == 126:
        size = int.from_bytes(stream.read(2), 'big')
    return json.loads(stream.read(size))['event']


with tls.wrap_socket(socket.create_connection((host, 443), 10), server_hostname=host) as ws:
    key = base64.b64encode(os.urandom(16)).decode()
    ws.sendall((f"GET /app/{env['REVERB_APP_KEY']}?protocol=7 HTTP/1.1\r\n"
                f"Host: {host}\r\nOrigin: https://{host}\r\nUpgrade: websocket\r\n"
                f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\n"
                "Sec-WebSocket-Version: 13\r\n\r\n").encode())
    stream = ws.makefile('rb')
    require(b' 101 ' in stream.readline(), 'Actualización WSS')
    while stream.readline() not in (b'\r\n', b''):
        pass
    require(receive(stream) == 'pusher:connection_established', 'Conexión Reverb')
    payload = b'{"event":"pusher:subscribe","data":{"channel":"infra-check"}}'
    mask = os.urandom(4)
    ws.sendall(bytes([129, 128 + len(payload)]) + mask +
               bytes(v ^ mask[i % 4] for i, v in enumerate(payload)))
    require(receive(stream) == 'pusher_internal:subscription_succeeded', 'Suscripción')
    with open('scripts/check.php', 'rb') as source:
        subprocess.run(['docker', 'compose', 'exec', '-T', 'php', 'php'], stdin=source, check=True)
    require(receive(stream) == 'infra.ok', 'Evento')
    print('Evento técnico recibido por WSS desde Laravel mediante Reverb y Nginx')
