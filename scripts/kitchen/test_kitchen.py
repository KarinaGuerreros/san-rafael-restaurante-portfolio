"""Reutiliza la pila efímera de Atención y sus regresiones. No ejecuta migraciones."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import secrets
import sys
import time
from unittest.mock import patch

from screens import browser

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts/attention'))
import test_attention as previous
from test_attention import Client, URL, PASSWORD, ADMIN, sql, docker

regressions = previous.test


def login(name, password=PASSWORD):
    user = Client()
    user.login(name, password)
    return user


def finish(cook, order, state, code=200, key=None):
    return cook.call('POST', 'cocina/pedidos/'+str(order['id']),
                     dict(estado=state, version=order['version']), code, key)


def test(stack, tmp, key):
    # Guardar las capturas anteriores únicamente en el directorio efímero.
    def setup_users(cid, php):
        password = scenarios(cid, php)
        manager = login('lucia.s', password)
        manager.call('GET', 'cocina', status=403)
        manager.call('POST', 'cocina/pedidos/1', {}, 403)
        return password

    scenarios = previous.scenarios
    with patch.object(previous, 'ROOT', tmp), patch.object(previous, 'scenarios', setup_users):
        regressions(stack, tmp, key)
    cid = stack('ps', '-q', 'mysql')
    assert '/var/lib/mysql' in docker('inspect', '--format', '{{json .HostConfig.Tmpfs}}', cid)
    stack('start', 'reverb')
    first = login('cocina')
    cook = login('cocina')
    first.call('GET', 'cocina', status=401)
    Client().call('GET', 'cocina', status=401)
    waiter = login('mateo.r')
    other = login('ana.p')
    for user in [waiter, other, login('admin', ADMIN), login('elena.r')]:
        user.call('GET', 'cocina', status=403)
        user.call('POST', 'cocina/pedidos/1', {}, 403)
    cook.call('GET', 'cocina/avisos', status=403)
    cook.call('GET', 'atencion', status=403)
    waiter.call('POST', 'canales/atencion', dict(socket_id='1.2', channel_name='private-atencion.99999'), 403)
    queue = cook.call('GET', 'cocina')['pedidos']
    assert queue and {p['modalidad'] for p in queue} == {'MESA', 'RECOJO', 'DELIVERY'}
    assert all(set(p) == {'id', 'version', 'observacion', 'modalidad', 'mesa', 'inicio', 'lineas'} for p in queue)
    assert [p['id'] for p in queue] == list(map(int, sql(cid, """SELECT id FROM pedidos
        WHERE estado_cocina='EN_PREPARACION' ORDER BY enviado_en,id""").splitlines()))
    assert all(set(line) == {'pedido_id', 'nombre', 'cantidad', 'tipo'} for p in queue for line in p['lineas'])
    print('OK sesión exclusiva, permisos, datos mínimos y cola ordenada')
    original = sql(cid, 'SELECT * FROM lineas_pedido ORDER BY id')
    accounts = sql(cid, 'SELECT * FROM cuentas ORDER BY id')
    order = queue[0]
    finish(cook, order, 'OTRO', 422)
    finish(cook, dict(order, version=order['version']+1), 'LISTO', 409)
    cook.call('POST', 'cocina/pedidos/'+str(order['id']), {}, 419, csrf=False)
    token = secrets.token_hex(16)
    result = finish(cook, order, 'LISTO', key=token)
    assert result['segundos'] >= 0 and result['finalizado_en'] >= result['enviado_en']
    assert finish(cook, order, 'LISTO', key=token) == result
    finish(cook, order, 'CANCELADO', 409, token)
    finish(cook, order, 'CANCELADO', 409)
    def race(state):
        try:
            return finish(cook, queue[1], state)['estado_cocina']
        except AssertionError as error:
            assert error.args[0][-1] == 409, error
            return None
    with ThreadPoolExecutor(2) as pool:
        assert list(pool.map(race, ['CANCELADO', 'LISTO'])).count(None) == 1
    for ticket in queue[2:]:
        finish(cook, ticket, 'CANCELADO')
    assert cook.call('GET', 'cocina')['pedidos'] == []
    assert sql(cid, 'SELECT * FROM lineas_pedido ORDER BY id') == original
    assert sql(cid, 'SELECT * FROM cuentas ORDER BY id') == accounts
    print('OK transiciones concurrentes, reintentos, duración y conservación de líneas y cuentas')

    account = waiter.call('POST', 'atencion/mesas/1/abrir', {})['id']
    def draft(target, note):
        items = []
        for i, quantity in [(1, 2), (9, 1)]:
            article = waiter.call('GET', f'carta/{i}/disponible')
            items.append(dict(articulo_id=i, cantidad=quantity, revision=article['revision']))
        return waiter.call('POST', 'atencion/pedidos', dict(target, lineas=items, observacion=note))['id']

    def send(i):
        waiter.call('POST', f'atencion/pedidos/{i}/enviar', dict(version=1))

    dish = waiter.call('GET', 'carta/1/disponible')['nombre']
    dine = draft(dict(cuenta_id=account), 'Un plato sin sal.')
    finish(cook, dict(id=dine, version=1), 'LISTO', 404)
    pickup = draft(dict(modalidad='RECOJO'), 'Salsas aparte.')
    delivery = draft(dict(modalidad='DELIVERY', nombre_entrega='Privado', direccion='Solo para Atención',
                          telefono='000000000'), 'Sin ají.')
    output = ROOT/'docs/evidencias/cocina'
    with browser(tmp, URL, 'cocina', PASSWORD, output, 1440, 900) as board, \
            browser(tmp, URL, 'mateo.r', PASSWORD, output, 1024, 768) as tablet:
        board.wait('Sin pedidos en cola')
        board.screen('01-vacia')
        # El orden de envío es distinto del orden de creación.
        send(pickup)
        board.until(f'!!document.querySelector("[data-order=\'{pickup}\']")', 2.8)
        send(dine)
        send(delivery)
        board.until('document.querySelectorAll(".k-grid article").length === 3', 2.8)
        assert board.js('return [...document.querySelectorAll("[data-order]")].map(e=>+e.dataset.order)') == [pickup, dine, delivery]
        for label in ['Mesa 01', 'Recojo', 'Delivery', 'Un plato sin sal.', '2 '+dish, 'Porción de papas']:
            board.wait(label)
        assert not board.js('return /Privado|Solo para Atención|000000000|S\\//.test(document.body.innerText)')
        board.until('document.querySelector(".k-head b").innerText !== "00:00"')
        board.screen('02-preparacion')
        board.click('.k-grid article:first-child .k-actions button:last-child')
        tablet.until(f'!!document.querySelector("[data-notice=\'{pickup}\']")', 2.8)
        tablet.wait(f'Pedido {pickup:03} listo')
        board.until('document.querySelectorAll(".k-grid article").length === 2')
        board.click('.k-grid article:first-child .k-actions button:first-child')
        board.wait('Cancelar pedido')
        board.screen('03-confirmacion')
        board.click('dialog footer button:last-child')
        tablet.wait(f'Pedido {dine:03} cancelado')
        tablet.screen('04-avisos')
        assert not other.call('GET', 'cocina/avisos')['avisos']
        board.until('document.querySelectorAll(".k-grid article").length === 1')
        print('OK Firefox WSS, recepción, estados y avisos privados para el autor')
        stack('stop', '--timeout', '2', 'reverb')
        board.wait('Reconectando avisos')
        offline = draft(dict(modalidad='RECOJO'), 'Pedido recuperado')
        send(offline)
        board.wait('Pedido recuperado')
        board.resize(1024, 768)
        board.screen('05-respaldo')
        stack('start', 'reverb')
        board.until('!document.querySelector(".k-warning")', 35)
        tablet.until('!document.querySelector(".k-warning")', 35)
        assert board.js('return document.querySelectorAll(".k-grid article").length') == 2
        board.resize(768, 1024)
        board.screen('06-reconexion')
        print('OK caída, sondeo de respaldo, reconexión y cola sin duplicados')
        login('cocina')
        board.until('!!document.querySelector(".login")', 18)
        print('OK bloqueo visual tras reemplazo de la sesión de Cocina')


if __name__ == '__main__':
    with patch.object(previous, 'test', test):
        previous.main()
