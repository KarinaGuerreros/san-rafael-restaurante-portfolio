"""Inventario en la pila efímera v1.2 con regresiones de Compras y Caja."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
import os
import secrets
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts/purchases'))
import test_purchases as purchases
from test_cash import login, sql, ADMIN, PASSWORD, URL, race


def test(stack, tmp, key):
    with patch.object(purchases, 'ROOT', tmp):
        purchases.test(stack, tmp, key)
    cid = stack('ps', '-q', 'mysql')
    a, b = login('lucia.m'), login('rosa.v')
    path = 'inventario'
    for user in [login('admin', ADMIN), login('elena.r'), login('cocina'), login('mateo.r')]:
        user.call('GET', path, status=403)
        for action in ['productos', 'salidas', 'verificar']:
            user.call('POST', path+'/'+action, {}, 403)
        user.call('PUT', path+'/productos/1', {}, 403)

    def view():
        return a.call('GET', path)

    def item(pid):
        return next(p for p in view()['productos'] if p['id'] == pid)

    today = view()['fecha']

    def day(offset):
        return (date.fromisoformat(today) + timedelta(days=offset)).isoformat()

    assert item(2)['disponible'] == '2.000'
    bife = item(1)
    assert bife['disponible'] == ('19.000' if os.getenv('API_ONLY') else '26.000')
    product = dict(nombre='Costillas', categoria='CARNES', unidad='KG', clasificacion='CONGELADO')

    def create(**changes):
        return a.call('POST', path+'/productos', dict(product, **changes))['id']

    a.call('POST', path+'/productos', dict(product, unidad='CAJA'), 422)
    a.call('POST', path+'/productos', dict(product, clasificacion='OTRO'), 422)
    a.call('POST', path+'/productos', dict(product, saldo='100'), 422)
    a.call('POST', path+'/productos', product, 419, csrf=False)
    pid = create()
    edit = dict(product, nombre='Costilla', revision=item(pid)['revision'], clasificacion='REFRIGERADO')
    a.call('PUT', f'{path}/productos/{pid}', edit)
    b.call('PUT', f'{path}/productos/{pid}', edit, 409)
    assert item(pid)['nombre'] == 'Costilla' and item(pid)['disponible'] == '0.000'

    def prepare(pid, amount, offset):
        doc = dict(fecha=today, proveedor='Ensayo '+secrets.token_hex(4), lineas=[dict(producto_id=pid, cantidad=amount)])
        oid = a.call('POST', 'compras', doc)['id']
        line = int(sql(cid, f'SELECT id FROM lineas_compra WHERE compra_id={oid}'))
        return dict(lineas=[dict(linea_compra_id=line, recibida=amount, aceptada=amount,
                                clasificacion=item(pid)['clasificacion'], vence_el=day(offset) if offset is not None else None)])

    def add(pid, amount, offset):
        return a.call('POST', 'compras/recepciones', prepare(pid, amount, offset))['id']

    def body(pid, amount, kind='ENTREGA_COCINA'):
        data = dict(producto_id=pid, cantidad=amount, fecha=today, tipo=kind, revision=item(pid)['revision'])
        if kind != 'ENTREGA_COCINA':
            data['motivo'] = 'Retiro de prueba'
        return data

    def send(user, data, status=200, token=None):
        return user.call('POST', path+'/salidas', data, status, token)

    late = add(pid, '8', 8)
    early = add(pid, '5', 4)
    add(pid, '2', -1)
    assert item(pid)['disponible'] == '13.000' and item(pid)['vencido'] == '2.000'
    assert [e['alerta'] for e in item(pid)['entradas']] == [True, True, False]
    send(a, body(pid, '14'), 409)
    send(a, body(pid, '0'), 422)
    send(a, body(pid, '-2'), 422)
    send(a, body(2, '0.5'), 422)
    send(a, dict(body(pid, '1', 'MALOGRADO'), motivo=' '), 422)
    send(a, dict(body(pid, '1'), fecha=day(-1)), 409)
    token = secrets.token_hex(16)
    request = body(pid, '7')
    with ThreadPoolExecutor(2) as pool:
        ids = list(pool.map(lambda _: send(a, request, token=token)['id'], range(2)))
    assert ids[0] == ids[1] and item(pid)['disponible'] == '6.000'
    assert a.call('POST', path+'/verificar', {}, key=token)['resultado']['resultado_id'] == ids[0]
    send(b, request, 409, token)
    send(a, dict(request, cantidad='3'), 409, token)
    send(a, request, 409)
    parts = sql(cid, f"""SELECT r.recepcion_id,c.cantidad FROM consumos_recepcion c JOIN lineas_recepcion r
        ON r.id=c.linea_recepcion_id WHERE salida_id={ids[0]} ORDER BY c.id""").splitlines()
    assert parts == [f'{early}\t5.000', f'{late}\t2.000'], parts
    assert item(pid)['vencido'] == '2.000'
    send(a, body(pid, '3', 'VENCIDO'), 409)
    send(a, body(pid, '2', 'VENCIDO'))
    assert item(pid)['vencido'] == '0.000' and item(pid)['disponible'] == '6.000'
    send(a, body(pid, '0.125', 'MALOGRADO'))
    assert item(pid)['disponible'] == '5.875'
    print('OK permisos, producto, recepción, 5 + 2, caducidad, bajas y reenvío simultáneo')

    milk = create(nombre='Leche fresca', categoria='BEBIDAS', unidad='LITRO', clasificacion='REFRIGERADO')
    add(milk, '4', None)
    add(milk, '3', 7)
    add(milk, '6', 7)
    add(milk, '1', 0)
    entries = item(milk)['entradas']
    assert [e['dias'] for e in entries] == [0, 7, 7, None]
    assert [e['alerta'] for e in entries] == [True, True, True, False]
    send(a, body(milk, '3'))
    assert [e['restante'] for e in item(milk)['entradas']] == ['1.000', '6.000', '4.000']
    print('OK siete días, hoy, empate por antigüedad y sin fecha al final')

    for k1, k2 in [('ENTREGA_COCINA', 'ENTREGA_COCINA'), ('MALOGRADO', 'ENTREGA_COCINA'), ('MALOGRADO', 'MALOGRADO')]:
        add(2, '2', None)
        one, two = body(2, '3', k1), body(2, '3', k2)
        race([lambda: send(a, one), lambda: send(b, two)])
        assert item(2)['disponible'] == '1.000'
        add(2, '1', None)
    reception = prepare(2, '2', None)
    delivery = body(2, '1')

    def attempt():
        try:
            send(b, delivery)
            return True
        except AssertionError as error:
            assert error.args[0][-1] == 409
            return False

    with ThreadPoolExecutor(2) as pool:
        op = pool.submit(attempt)
        a.call('POST', 'compras/recepciones', reception)
        if not op.result():
            send(b, body(2, '1'))
    assert item(2)['disponible'] == '3.000'
    assert sql(cid, """SELECT count(*) FROM (SELECT l.id FROM lineas_recepcion l JOIN consumos_recepcion c
        ON c.linea_recepcion_id=l.id GROUP BY l.id HAVING SUM(c.cantidad)>MAX(l.aceptada)) x""") == '0'
    assert sql(cid, """SELECT count(*) FROM salidas s LEFT JOIN consumos_recepcion c ON c.salida_id=s.id
        WHERE c.id IS NULL""") == '0'
    print('OK entregas, bajas y recepción concurrentes, sin sobregiros ni salidas vacías')
    fish = create(nombre='Trucha', categoria='PESCADOS_MARISCOS')
    add(fish, '4', -2)
    assert item(fish)['disponible'] == '0.000' and item(fish)['vencido'] == '4.000'
    send(a, body(fish, '1'), 409)
    send(a, body(fish, '1', 'MALOGRADO'), 409)
    old = body(fish, '1.5', 'VENCIDO')
    retry = secrets.token_hex(16)
    assert send(a, old, token=retry) == send(a, old, token=retry)
    send(a, old, 409)
    assert item(fish)['vencido'] == '2.500'
    print('OK producto íntegramente vencido, entrega rechazada y baja única')
    add(pid, '2', -1)
    add(pid, '5', 3)
    if not os.getenv('API_ONLY'):
        from inventory_browser import run
        run(tmp, URL, PASSWORD, ROOT/'docs/evidencias/inventario')
        assert item(pid)['disponible'] == '3.875' and item(pid)['vencido'] == '0.000'


if __name__ == '__main__':
    with patch.object(purchases.cash.stack_runner, 'test', test):
        purchases.cash.stack_runner.main()
