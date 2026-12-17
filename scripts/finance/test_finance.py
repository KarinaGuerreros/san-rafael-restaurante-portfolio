"""Regresión previa, Gastos, siete reportes y exportaciones sobre MySQL efímero."""
from datetime import date, timedelta
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as XML
from zipfile import ZipFile
import os
import secrets
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts/inventory'))
import test_inventory as inventory
from test_cash import ADMIN, PASSWORD, URL, login, race, sql


def download(user, name, fmt, query='', output=None):
    with user.http.open(URL+'/api/reportes/'+name+'/'+fmt+query, timeout=30) as response:
        content = response.read()
        assert 'attachment' in response.headers['Content-Disposition']
    if output:
        output.mkdir(parents=True, exist_ok=True)
        (output/('resumen-prueba.'+fmt)).write_bytes(content)
    if fmt == 'pdf':
        assert content.startswith(b'%PDF')
        return subprocess.check_output(['pdftotext', '-layout', '-', '-'], input=content).decode()
    with ZipFile(BytesIO(content)) as book:
        assert not book.testzip()
        for part in book.namelist():
            if part.endswith('.xml'):
                XML.fromstring(book.read(part))
        sheet = book.read('xl/worksheets/sheet1.xml')
        assert b'<f>' not in sheet and b'<hyperlink ' not in sheet
        return sheet.decode()+book.read('xl/sharedStrings.xml').decode()


def test(stack, tmp, key):
    with patch.object(inventory, 'ROOT', tmp):
        inventory.test(stack, tmp, key)
    cid = stack('ps', '-q', 'mysql')
    admin, manager = login('admin', ADMIN), login('lucia.m')
    panel = lambda: admin.call('GET', 'gastos')
    today = panel()['hoy']
    yesterday = (date.fromisoformat(today) - timedelta(days=1)).isoformat()
    basic = ['ventas', 'ingresos', 'compras']
    restricted = ['resumen', 'gastos', 'existencias', 'vencimientos']
    for actor in [manager, login('elena.r'), login('mateo.r'), login('cocina')]:
        for method, path in [('GET','gastos'), ('POST','gastos'), ('PUT','gastos/1'), ('POST','gastos/1/pago'),
                             ('POST','gastos/categorias'), ('PUT','gastos/categorias/1'), ('POST','gastos/verificar')]:
            actor.call(method, path, None if method == 'GET' else {}, 403)
        for name in restricted + ([] if actor is manager else basic):
            for suffix in ['', '/pdf', '/xlsx']:
                actor.call('GET', 'reportes/'+name+suffix, status=403)
    print('OK permisos por cargo, consultas y descargas')
    admin.call('POST','gastos/categorias',dict(nombre='Gas'),419,csrf=False)
    cat = admin.call('POST','gastos/categorias',dict(nombre='Gas'))['id']
    admin.call('POST','gastos/categorias',dict(nombre='gas'),409)
    old = next(c['revision'] for c in panel()['categorias'] if c['id'] == cat)
    admin.call('PUT',f'gastos/categorias/{cat}', dict(nombre='Servicios', revision=old))
    assert next(c['nombre'] for c in panel()['categorias'] if c['id'] == cat) == 'Servicios'
    small, = panel()['gastos']
    assert small['importe'] == '90.00'
    payment = dict(medio='Transferencia', pagado_el=today)
    admin.call('POST',f"gastos/{small['id']}/pago",dict(payment,revision=small['revision']),403)
    data = dict(tipo='GENERAL', concepto='Electricidad', importe='150.00', fecha=yesterday,
                codigo_comprobante='000041', estado='PENDIENTE', categoria_id=cat)
    for change in [dict(importe='0.00'),dict(importe='1.004'),dict(tipo='MENOR_CAJA'),dict(estado='PAGADO'),
                   dict(codigo_comprobante=' '),dict(medio='Tarjeta'),dict(categoria_id=999)]:
        admin.call('POST','gastos',dict(data,**change),422)
    token = secrets.token_hex(16)
    gid = admin.call('POST','gastos',data,key=token)['id']
    assert admin.call('POST','gastos',data,key=token)['id'] == gid
    assert admin.call('POST','gastos/verificar',{},key=token)['resultado']['resultado_id'] == gid
    admin.call('POST','gastos',dict(data,concepto='Otro'),409,token)

    def expense():
        return next(g for g in panel()['gastos'] if g['id'] == gid)

    edit = dict(data, revision=expense()['revision'], importe='150.37')
    del edit['estado']
    admin.call('PUT',f'gastos/{gid}',edit)
    admin.call('PUT',f'gastos/{gid}',edit,409)
    pay = f'gastos/{gid}/pago'
    admin.call('POST',pay,dict(payment,revision=edit['revision']),409)
    paid = dict(payment,revision=expense()['revision'])
    race([lambda: admin.call('POST',pay,paid),lambda: admin.call('POST',pay,paid)])
    assert expense()['estado']=='PAGADO' and expense()['medio']=='Transferencia'
    admin.call('POST',pay,paid,409)
    admin.call('PUT',f'gastos/{gid}',edit,409)
    admin.call('POST','gastos',dict(data,fecha=today,concepto='Mantenimiento',tipo='EXTRAORDINARIO',
        codigo_comprobante='000042',estado='PAGADO',importe='25.11',**payment))
    pending = admin.call('POST','gastos',dict(data,fecha=today,concepto='Reparación <f>1+1</f>',codigo_comprobante='000043',importe='10.07'))
    print('OK categorías, gasto menor protegido, pendientes, edición, pago directo y carrera de pagos')

    def report(name, query='', user=admin):
        return user.call('GET','reportes/'+name+query)

    for name in basic:
        assert report(name,user=manager) == report(name)
    # Conciliar contra las filas de origen antes de cambiar las fechas del ensayo.
    checks = {
        'cobros repetidos': 'SELECT cuenta_id FROM cobros GROUP BY cuenta_id HAVING COUNT(*) > 1',
        'recepciones repetidas': '''SELECT linea_compra_id FROM lineas_recepcion
            GROUP BY linea_compra_id HAVING COUNT(*) > 1''',
        'consumo excesivo': '''SELECT r.id FROM lineas_recepcion r
            JOIN consumos_recepcion c ON c.linea_recepcion_id=r.id
            GROUP BY r.id, r.aceptada HAVING SUM(c.cantidad)>r.aceptada''',
        'cobro sin cierre': '''SELECT c.id FROM cobros c LEFT JOIN cuentas a ON a.id=c.cuenta_id
            WHERE a.cerrada_en IS NULL OR a.mesa_activa IS NOT NULL''',
        'pago inconsistente': '''SELECT id FROM compras WHERE (estado='PAGADA') <>
            (pagada_en IS NOT NULL AND medio IS NOT NULL AND pagada_por IS NOT NULL)''',
    }
    for problem, query in checks.items():
        assert not sql(cid, query), problem
    assert sql(cid, '''SELECT SUM(c.importe) FROM cobros c JOIN cuentas a ON a.id=c.cuenta_id
        WHERE c.anulado_en IS NULL AND a.anulada_en IS NULL''') == '109.00'
    assert sql(cid, f"SELECT SUM(importe) FROM gastos WHERE pagado_el='{today}'") == '265.48'
    print('OK integridad de cobros, recepciones, consumos, compras y gastos en MySQL')
    sales = report('ventas')
    assert list(sales['totales'].values()) == ['109.00',4,4], sales
    assert sales['secciones'][0]['filas'] == [['Parrilla personal','4','98.00']], sales
    assert len(report('ingresos')['secciones'][0]['filas']) == 3
    assert list(report('gastos')['totales'].values()) == ['115.11','10.07','125.18']
    assert list(report('resumen')['totales'].values()) == ['109.00','265.48','10.07']
    query = f'?desde={yesterday}&hasta={today}&comparar=mensual'
    assert list(report('gastos',query)['totales'].values()) == ['265.48','10.07','275.55']
    assert report('resumen',query)['secciones'][0]['titulo']=='Comparación mensual'
    admin.call('GET',f'reportes/gastos?desde={today}&hasta={yesterday}',status=422)
    admin.call('GET','reportes/gastos/pdf?desde=ayer',status=422)
    assert not report('resumen','?desde=2000-01-01&hasta=2000-01-01')['secciones']
    docs = report('compras','?proveedor=Carnes')
    assert list(docs['totales'].values()) == ['963.03',4,1], docs
    assert len(docs['secciones'][1]['filas'])==5
    total = Decimal(sql(cid, 'SELECT SUM(total_manual) FROM compras'))
    assert Decimal(report('compras')['totales']['Compras (S/)']) == total
    assert any(r[:2]==['Arroz','3.000'] for r in report('existencias')['secciones'][0]['filas'])
    assert any(r[0]=='Leche fresca' and r[1]=='7.000' and r[5]==7 for r in report('vencimientos')['secciones'][0]['filas'])
    for name in ['existencias','vencimientos']:
        assert not report(name,'?desde=2000-01-01&hasta=2000-01-01')['secciones'][0]['filas']
    print('OK cobros únicos, cuatro pedidos, platos sin adicionales, cancelación, anulación, compras y saldos')
    for name in restricted+basic:
        for fmt in ['xlsx','pdf']:
            body = download(manager if name in basic else admin, name, fmt)
            expected = dict(resumen='265.48', gastos='000043', ventas='109.00', compras='321.01',
                            ingresos='60.00', existencias='Arroz', vencimientos='Leche')
            assert expected[name] in body, (name,fmt,body[:600])
            if name in basic:
                assert 'Reparación' not in body
    for fmt in ['xlsx','pdf']:
        subset = download(manager,'compras',fmt,'?proveedor=Carnes')
        assert '963.03' in subset and 'Distribuidora' not in subset
    print('OK 16 descargas, PDF con texto, Excel XML sin fórmulas, filtros y permisos')
    row = next(g for g in panel()['gastos'] if g['id']==pending['id'])
    admin.call('PUT',f"gastos/{row['id']}",dict(edit,fecha=today,importe='10.07',concepto='Reparación de grifo',
               codigo_comprobante='000043',revision=row['revision']))
    # Dos períodos de distinta duración, con datos sintéticos, para comprobar la comparación.
    prior = (date.fromisoformat(today).replace(day=1) - timedelta(days=10)).isoformat()
    admin.call('POST','gastos',dict(data,fecha=prior,concepto='Agua',importe='38.19',
               codigo_comprobante='000044',estado='PAGADO',medio='Efectivo',pagado_el=prior))
    comparison = f'?desde={prior}&hasta={today}&comparar=mensual'
    summary = report('resumen',comparison)
    assert [r[1:] for r in summary['secciones'][0]['filas']] == [['0.00','38.19','0.00'],['109.00','265.48','10.07']]
    assert len(report('resumen',comparison.replace('mensual','semanal'))['secciones'][0]['filas']) == 2
    for fmt in ['xlsx','pdf']:
        body = download(admin,'resumen',fmt,comparison,ROOT/'docs/evidencias/gastos-reportes')
        assert '303.67' in body and '38.19' in body and '265.48' in body
    print('OK comparaciones mensuales y semanales, gastos pagados 38.19 + 265.48 = 303.67')
    if not os.getenv('API_ONLY'):
        from finance_browser import run
        run(tmp, URL, ADMIN, PASSWORD, ROOT/'docs/evidencias/gastos-reportes', prior)
        admin = login('admin', ADMIN)
    # Instantes a ambos lados de la medianoche de Lima, solo en el esquema temporal.
    sql(cid, """UPDATE cobros SET cobrado_en=CASE WHEN importe=60 THEN '2026-01-02 04:59:59.999999'
        ELSE '2026-01-02 05:00:00' END WHERE anulado_en IS NULL""")
    for day, amount in [('2026-01-01','60.00'), ('2026-01-02','49.00')]:
        assert report('ventas',f'?desde={day}&hasta={day}')['totales']['Total vendido (S/)']==amount
    print('OK límites UTC y Lima')


if __name__ == '__main__':
    with patch.object(inventory.purchases.cash.stack_runner, 'test', test):
        inventory.purchases.cash.stack_runner.main()
