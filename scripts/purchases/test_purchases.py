"""Regresión de Caja y pruebas de Compras en la misma pila temporal sin datos reales."""
from datetime import date, timedelta
import os
import secrets
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts/cash'))
import test_cash as cash
from test_cash import ADMIN, PASSWORD, URL, login, sql, race


def test(stack, tmp, key):
    with patch.dict(os.environ, API_ONLY='1'):
        cash.test(stack, tmp, key)
    cid = stack('ps', '-q', 'mysql')
    admin = login('admin', ADMIN)
    admin.call('POST', 'usuarios', dict(nombre='Rosa V.', login='rosa.v', cargo='GERENTE', password=PASSWORD))
    a, b = login('lucia.m'), login('rosa.v')

    def post(user, path, body, status=200, token=None):
        return user.call('POST', 'compras'+('/'+path if path else ''), body, status, token)

    def panel(user=a):
        return user.call('GET', 'compras')

    for name in ['cocina', 'mateo.r', 'elena.r']:
        denied = login(name)
        denied.call('GET', 'compras', status=403)
        post(denied, '', {}, 403)
    for path in ['necesidades', 'importes', 'pagos', 'recepciones']:
        post(admin, path, {}, 403)
    assert not panel()['productos']
    sql(cid, """INSERT INTO productos(nombre,categoria,unidad,clasificacion) VALUES
        ('Bife ancho','CARNES','KG','REFRIGERADO'),('Arroz','ABARROTES','PAQUETE','SECO')""")
    today = panel()['fecha']
    line = dict(producto_id=1, cantidad='10')
    need = dict(line, fecha=today)
    nid = post(a, 'necesidades', need)['id']
    edit = dict(need, id=nid, anterior='1/10.000', cantidad='12')
    post(a, 'necesidades', edit)
    post(b, 'necesidades', edit, 409)
    assert panel()['necesidades'][0]['cantidad'] == '12.000' and not panel(admin)['necesidades']
    basic = dict(fecha=today, proveedor='Carnes del Valle', lineas=[line])
    values = dict(precio_manual='32.1234', importe_manual='319.99')
    doc = dict(basic, lineas=[dict(line, **values)], total_manual='321.01')
    post(admin, '', doc, 422)
    post(a, '', dict(basic, lineas=[dict(line, proveedor='Otro')]), 422)
    post(a, '', dict(basic, lineas=[dict(producto_id=2, cantidad='0.1')]), 422)
    token = secrets.token_hex(16)
    with ThreadPoolExecutor(2) as pool:
        x, y = pool.map(lambda f: f()['id'], [lambda: post(admin, '', dict(basic, lineas=[dict(line, cantidad='11')])), lambda: post(a, '', doc, token=token)])
    assert x != y and post(a, '', doc, token=token)['id'] == y
    post(a, '', basic, 409, token)
    assert post(a, 'verificar', {}, token=token)['resultado']['resultado_id'] == y
    assert not post(b, 'verificar', {}, token=token)['resultado']
    orders = {o['id']: o for o in panel()['compras']}
    assert len(orders) == 2 and orders[y]['estado'] == 'PENDIENTE_DE_PAGO'
    assert orders[y]['total_manual'] == '321.01' and orders[x]['total_manual'] is None
    assert all(orders[y]['lineas'][0][k] == v for k, v in values.items())
    payment = dict(compra_id=x, importe='321.01', medio='TRANSFERENCIA', fecha=today)
    post(a, 'pagos', payment, 422)
    amounts = dict(compra_id=x, lineas=[dict(id=orders[x]['lineas'][0]['id'], **values)], total_manual='321.01')
    post(a, 'importes', amounts)
    post(a, 'pagos', dict(payment, importe='320.00'), 422)
    post(a, 'pagos', dict(payment, medio='YAPE'), 422)
    race([lambda: post(a, 'pagos', payment), lambda: post(b, 'pagos', payment)])
    post(a, 'pagos', payment, 409)
    post(a, 'importes', amounts, 409)
    assert sql(cid, f"SELECT estado FROM compras WHERE id={x}") == 'PAGADA'
    print('OK roles, necesidades, dos compras concurrentes, importes independientes, reintento y pago único')

    def stock():
        return sql(cid, """SELECT COALESCE(SUM(r.aceptada-COALESCE(c.usada,0)),0)
            FROM lineas_recepcion r JOIN lineas_compra l ON l.id=r.linea_compra_id
            LEFT JOIN (SELECT linea_recepcion_id,SUM(cantidad) usada FROM consumos_recepcion
                       GROUP BY linea_recepcion_id) c ON c.linea_recepcion_id=r.id WHERE l.producto_id=1""")

    expiry = (date.fromisoformat(today) + timedelta(days=30)).isoformat()

    def entry(order):
        return dict(linea_compra_id=order['lineas'][0]['id'], recibida='9', aceptada='7',
                    clasificacion='CONGELADO', vence_el=expiry,
                    observacion_faltante='Falta 1 kg', motivo_devolucion='Producto en mal estado')

    def receive(user, rows, status=200, token=None):
        return post(user, 'recepciones', dict(lineas=rows), status, token)

    post(a, 'pagos', dict(payment, compra_id=y, medio='EFECTIVO'))
    assert sql(cid, f"SELECT estado FROM compras WHERE id={y}") == 'PAGADA'
    row = entry(orders[y])
    for change in [dict(aceptada='10'), dict(aceptada='-1'), dict(observacion_faltante=' '),
                   dict(motivo_devolucion=None), dict(clasificacion='FRIO'), dict(vence_el='2027-02-29')]:
        receive(a, [dict(row, **change)], 422)
    receive(a, [row, row], 422)
    receive(a, [row, dict(entry(orders[x]), aceptada='20')], 422)
    assert float(stock()) == 0 and sql(cid, 'SELECT COUNT(*) FROM recepciones') == '0'
    keys = [secrets.token_hex(16) for _ in range(2)]
    results = race([lambda: receive(a, [row], token=keys[0]), lambda: receive(b, [row], token=keys[1])])
    i = results.index(None) ^ 1
    assert receive([a, b][i], [row], token=keys[i])['id'] == results[i]
    receive(a, [entry(orders[x]), row], 409)
    assert stock() == '7.000'
    closed = next(o for o in panel()['compras'] if o['id'] == y)['lineas'][0]
    assert (closed['faltante'], closed['devuelta'], closed['vence_el']) == ('1.000', '2.000', row['vence_el'])
    assert sql(cid, 'SELECT clasificacion FROM productos WHERE id=1') == 'CONGELADO'
    def bife():
        products = a.call('GET', 'inventario')['productos']
        return next(product for product in products if product['id'] == 1)

    received = bife()
    assert received['disponible'] == '7.000'
    delivery = dict(producto_id=1, cantidad='2', fecha=today, tipo='ENTREGA_COCINA', revision=received['revision'])
    a.call('POST', 'inventario/salidas', delivery)
    assert stock() == bife()['disponible'] == '5.000'
    receive(a, [row], 409)
    assert stock() == '5.000'
    # La advertencia revierte la reserva y el alta. Revisar nunca equivale a pagar.
    origin = post(a, 'necesidades', need)['id']
    linked = dict(doc['lineas'][0], necesidad_id=origin, origen=today+'/10.000')
    same = dict(doc, proveedor='CARNES  del Valle', lineas=[dict(linked, cantidad='10.000')])
    post(admin, '', dict(basic, lineas=[dict(line, necesidad_id=origin, origen=today+'/10.000')]), 422)
    post(a, '', dict(doc, lineas=[linked, linked]), 422)
    post(a, '', dict(doc, lineas=[dict(linked, origen=today+'/9.000')]), 409)
    post(a, '', dict(doc, lineas=[dict(linked, producto_id=2)]), 409)
    post(a, '', dict(doc, lineas=[dict(linked, necesidad_id=999)]), 409)
    reviews = []
    for user in [a, b]:
        warning = post(user, '', same, 422)['errors']
        assert f'Compra {y} (importes iguales)' in warning['compra'][0]
        reviews.append(dict(same, revision_duplicado=warning['revision_duplicado'][0]))
    post(b, '', reviews[0], 422)
    assert sql(cid, 'SELECT COUNT(*) FROM compras') == '2'
    keys = [secrets.token_hex(16) for _ in range(2)]
    winners = race([lambda: post(a, '', reviews[0], token=keys[0]),
                    lambda: post(b, '', reviews[1], token=keys[1])])
    winner = winners.index(None) ^ 1
    z = winners[winner]
    assert post([a,b][winner], '', reviews[winner], token=keys[winner])['id'] == z
    assert sql(cid, f'SELECT compra_id FROM lineas_compra WHERE necesidad_id={origin}') == str(z)
    assert sql(cid, 'SELECT COUNT(*) FROM compras') == '3'
    assert sql(cid, 'SELECT COUNT(*) FROM lineas_compra WHERE necesidad_id IS NULL') == '2'
    assert [n['id'] for n in panel()['necesidades']] == [nid]
    assert 'ya se utilizó' in post(b, '', same, 409)['message']
    post(a, 'necesidades', dict(edit, id=origin), 409)
    print('OK uso único concurrente, directas, cambio de producto, edición bloqueada, aviso y confirmación')
    other = next(o for o in panel()['compras'] if o['id'] == z)
    with ThreadPoolExecutor(2) as pool:
        assert len(set(pool.map(lambda pair: receive(pair[0], [entry(pair[1])])['id'], [(a, orders[x]), (b, other)]))) == 2
    assert stock() == '19.000'
    print('OK recepción, reversión completa, diferencias, vencimiento, dos gerentes, saldo 0 → 7 → 5 → 19 kg')
    # Verificación conjunta de dos documentos sin agrupar los desembolsos.
    rice = dict(producto_id=2, cantidad='2')
    first = post(admin, '', dict(basic, lineas=[rice, rice]))['id']
    second = post(a, '', dict(basic, proveedor='Distribuidora Sur', lineas=[rice]))['id']
    group = [l for order in panel()['compras'] if order['id'] in [first, second] for l in order['lineas']]
    assert len(group) == 3
    rows = [dict(linea_compra_id=l['id'], recibida='2', aceptada='2', clasificacion='SECO') for l in group]
    rows[0].update(recibida='0', aceptada='0', observacion_faltante='No entregado')
    rows[1].update(aceptada='0', motivo_devolucion='Envase abierto')
    receipt = receive(a, rows)['id']
    assert sql(cid, f'SELECT SUM(aceptada) FROM lineas_recepcion WHERE recepcion_id={receipt}') == '2.000'
    assert sql(cid, f"SELECT COUNT(*) FROM compras WHERE id IN ({first},{second}) AND estado='PENDIENTE_DE_PAGO'") == '2'
    print('OK recepción conjunta, faltante total, devolución completa y pagos independientes')
    if not os.getenv('API_ONLY'):
        from walkthrough import run
        run(tmp, URL, PASSWORD, ROOT/'docs/evidencias/compras', expiry)
        assert stock() == '26.000'
        assert not panel()['necesidades']
        assert sql(cid, f'SELECT COUNT(*) FROM lineas_compra WHERE necesidad_id={nid}') == '1'


if __name__ == '__main__':
    with patch.object(cash.stack_runner, 'test', test):
        cash.stack_runner.main()
