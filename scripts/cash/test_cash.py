"""Caja en HTTPS con la pila desechable de Atención y estructura vacía v1.2."""
from concurrent.futures import ThreadPoolExecutor
import os
import json
import urllib.request
from pathlib import Path
import re
import secrets
import subprocess
import time
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts/attention'))
import test_attention as stack_runner
from test_attention import ADMIN, PASSWORD, Client, URL, populate
from run import docker, instance, verify, sql, PROJECT, DB


def login(name, password=PASSWORD):
    user = Client()
    user.login(name, password)
    return user


def post(user, action, body, status=200, key=None):
    return user.call('POST', 'caja/'+action, body, status, key)


def view(user):
    return user.call('GET', 'caja')


def race(operations):
    def attempt(operation):
        try:
            return operation()['id']
        except AssertionError as exc:
            assert exc.args[0][-1] == 409, exc
            return None
    with ThreadPoolExecutor(2) as pool:
        results = list(pool.map(attempt, operations))
    assert results.count(None) == 1, results
    return results


def reopen_under_lock(cid, operation):
    """Observar la espera de Laravel en InnoDB sobre la mesa 8 del ensayo."""
    command = ['docker', 'exec', '-i', cid, 'sh', '-ec',
               'MYSQL_PWD="$MYSQL_PASSWORD" mysql -usr_app -h127.0.0.1 -BN --unbuffered '+DB]
    with ThreadPoolExecutor(1) as pool, subprocess.Popen(
            command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as session:
        session.stdin.write("START TRANSACTION; SELECT id FROM mesas WHERE id=8 FOR UPDATE;\n")
        session.stdin.flush()
        assert session.stdout.readline().strip() == '8'
        try:
            pending = pool.submit(operation)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline:
                waiting = stack_runner.sql(cid, """SELECT COUNT(*) FROM performance_schema.data_lock_waits w
                    JOIN performance_schema.data_locks l ON l.ENGINE_LOCK_ID=w.REQUESTING_ENGINE_LOCK_ID
                    WHERE l.OBJECT_SCHEMA=DATABASE() AND l.OBJECT_NAME='mesas' AND l.LOCK_DATA='8'""", admin=True)
                if int(waiting):
                    break
                time.sleep(.1)
            else:
                raise AssertionError('No se observó la espera sobre mesas')
        finally:
            session.stdin.write("ROLLBACK;\n")
            session.stdin.flush()
        result = pending.result()
    print('OK espera InnoDB observada en mesas y apertura tras liberar el bloqueo')
    return result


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
    admin = login('admin', ADMIN)
    for role, name, username in [('GERENTE', 'Lucía M.', 'lucia.m'), ('CAJERO', 'Elena R.', 'elena.r'),
                                  ('CAJERO', 'Eva T.', 'eva.t'), ('ATENCION', 'Mateo R.', 'mateo.r'),
                                  ('COCINA', 'Cocina', 'cocina')]:
        admin.call('POST', 'usuarios', dict(nombre=name, login=username, cargo=role, password=PASSWORD))
    manager, first, second, waiter, cook = map(login, ['lucia.m', 'elena.r', 'eva.t', 'mateo.r', 'cocina'])
    dish = dict(nombre='Parrilla personal', categoria='Parrillas', tipo='PLATO', disponible=True, precio='24.50')
    manager.call('POST', 'carta', dish)
    manager.call('POST', 'carta', dict(nombre='Porción de papas', tipo='ADICIONAL', disponible=True, precio='5.50'))

    manager.call('GET', 'carta')
    socket, event = stack_runner.subscription(key, cook)

    def order(target, item=1, qty=1, send=True, state=None):
        rev = waiter.call('GET', f'carta/{item}/disponible')['revision']
        body = dict(target, observacion='Sin ají', lineas=[dict(articulo_id=item, cantidad=qty, revision=rev)])
        oid = waiter.call('POST', 'atencion/pedidos', body)['id']
        if send:
            waiter.call('POST', f'atencion/pedidos/{oid}/enviar', dict(version=1))
            if target.get('cuenta_id') == service_id:
                event(oid)
                assert oid in [p['id'] for p in cook.call('GET', 'cocina')['pedidos']]
        if state:
            cook.call('POST', f'cocina/pedidos/{oid}', dict(estado=state, version=2))
            if target.get('cuenta_id') == service_id:
                event(oid, 'pedido.resuelto')
            notices = waiter.call('GET', 'cocina/avisos')['avisos']
            assert any(n['id'] == oid and n['estado_cocina'] == state for n in notices)
        return int(sql(cid, f'SELECT cuenta_id FROM pedidos WHERE id={oid}'))

    def table(n):
        return dict(cuenta_id=waiter.call('POST', f'atencion/mesas/{n}/abrir', {})['id'])

    def bill(user, aid):
        return next(a for a in view(user)['cuentas'] if a['id'] == aid)

    def charge(user, shift, aid, medium='EFECTIVO'):
        account = bill(user, aid)
        return dict(cuenta_id=aid, turno_id=shift, medio=medium, importe=account['total'], revision=account['revision'])

    def cancel(aid):
        return dict(cuenta_id=aid, revision=bill(manager, aid)['revision'], motivo='Solicitud de prueba')

    opening = dict(numero=1, dinero_inicial='100.00')
    Client().call('GET', 'caja', status=401)
    for user in [cook, waiter, admin]:
        user.call('GET', 'caja', status=403)
        post(user, 'cobros', {}, 403)
    for role, operations in [(manager, ['turnos','turnos/cerrar','cobros','comprobantes']),
                             (first, ['gastos-menores','cuentas/anular','cobros/anular'])]:
        for action in operations:
            post(role, action, {}, 403)
    first.call('POST', 'caja/turnos', opening, 419, csrf=False)
    post(first, 'turnos', dict(opening, dinero_inicial='-1.00'), 422)
    target = table(8)
    aid = service_id = target['cuenta_id']
    assert sql(cid, f"SELECT login FROM cuentas JOIN usuarios ON usuarios.id=mozo_id WHERE cuentas.id={aid}") == 'mateo.r'
    assert order(target, qty=2, state='LISTO') == aid
    assert order(target, 2, 2, state='LISTO') == aid
    order(target, 2, state='CANCELADO')
    socket.close()
    assert sql(cid, f'SELECT COUNT(*) FROM pedidos WHERE cuenta_id={aid}') == '3'
    takeaway = order(dict(modalidad='RECOJO'), state='LISTO')
    delivery = order(dict(modalidad='DELIVERY', nombre_entrega='Cliente', telefono='000', direccion='Prueba'))
    manager.call('POST', 'carta/1', dict(dish, precio='30.00'))
    if not os.getenv('API_ONLY'):
        from checkout_browser import walkthrough
        walkthrough(tmp, URL, PASSWORD, ROOT/'docs/evidencias/caja', aid, takeaway)
        assert sql(cid, f'SELECT importe FROM cobros WHERE cuenta_id={aid}') == '60.00'
        assert sql(cid, f'SELECT anulada_en IS NOT NULL FROM cuentas WHERE id={takeaway}') == '1'
        assert sql(cid, 'SELECT COUNT(*) FROM turnos_caja WHERE cerrado_en IS NULL') == '0'
        return

    assert not view(first)['cuentas']
    token = secrets.token_hex(16)
    t1 = post(first, 'turnos', opening, key=token)['id']
    assert post(first, 'turnos', opening, key=token)['id'] == t1
    post(first, 'turnos', dict(opening, numero=2), 409)
    post(second, 'turnos', opening, 409)
    t2 = post(second, 'turnos', dict(opening, numero=2, dinero_inicial='0.00'))['id']
    assert view(first)['cuentas'] == view(second)['cuentas']
    for user, turn in [(first, t1), (second, t2)]:
        post(user, 'turnos/cerrar', dict(turno_id=turn), 409)
    print('OK cinco cargos, CSRF, apertura, duplicados y pendientes comunes bloquean ambos cierres')

    assert sql(cid, f'SELECT id FROM cuentas WHERE mesa_activa=8') == str(aid)
    pay = charge(first, t1, aid)
    assert pay['importe'] == '60.00'
    post(second, 'cobros', pay, 403)
    for extra, status in [(dict(importe='1.00'), 409), (dict(medio=['YAPE','PLIN']), 422),
                          (dict(propina='1.00'), 422), (dict(medio='OTRO'), 422), (dict(revision='0'*64), 409)]:
        post(first, 'cobros', dict(pay, **extra), status)
    tax = dict(cuenta_id=aid, turno_id=t1, tipo='FACTURA', ruc='00000000001', razon_social='Prueba')
    post(first, 'comprobantes', dict(tax, ruc='1'), 422)
    ref = post(first, 'comprobantes', tax)['id']
    k = secrets.token_hex(16)
    # Perder el cuerpo HTTP. La única fuente del identificador será la verificación.
    request = urllib.request.Request(URL+'/api/caja/cobros', data=json.dumps(pay).encode(), headers={
        'Content-Type': 'application/json', 'Accept': 'application/json',
        'X-CSRF-TOKEN': first.csrf, 'Idempotency-Key': k,
    })
    first.http.open(request, timeout=10).close()
    receipt = post(first, 'verificar', {}, key=k)['resultado']['resultado_id']
    assert post(second, 'verificar', {}, key=k)['resultado'] is None
    assert post(first, 'cobros', pay, key=k)['id'] == receipt
    post(first, 'cobros', dict(pay, medio='PLIN'), 409, k)
    post(first, 'cobros', pay, 409)
    assert sql(cid, f'SELECT mesa_activa IS NULL AND cerrada_en=cobrado_en FROM cuentas JOIN cobros ON cuenta_id=cuentas.id WHERE cuentas.id={aid}') == '1'
    assert sql(cid, f'SELECT COUNT(*) FROM cobros WHERE cuenta_id={aid}') == '1'
    assert waiter.call('GET', 'atencion')['mesas'][7]['estado'] == 'DISPONIBLE'
    assert post(first, 'comprobantes', dict(tax, numero='F001-00001'))['id'] == ref
    post(first, 'comprobantes', dict(tax, numero='F001-00002'), 409)
    post(second, 'comprobantes', dict(tax, turno_id=t2), 403)
    post(first, 'comprobantes', dict(cuenta_id=takeaway, turno_id=t1, tipo='BOLETA'))
    print('OK históricos, cancelados, cobro único, rechazo parcial y mixto, liberación, reintento y referencias')
    expense = dict(turno_id=t1, categoria='Movilidad', concepto='Transporte', importe='90.00',
                   codigo_comprobante='T-001', fecha=view(manager)['fecha'])
    post(manager, 'gastos-menores', dict(expense, importe='160.01'), 409)
    k = secrets.token_hex(16)
    post(manager, 'gastos-menores', expense, key=k)
    post(manager, 'gastos-menores', expense, key=k)
    post(manager, 'gastos-menores', dict(expense, importe='70.01'), 409)
    assert len(view(first)['gastos']) == 1
    post(first, 'cobros', charge(first,t1,takeaway,'YAPE'))
    post(first, 'cobros', charge(first,t1,delivery,'PLIN'))
    post(manager, 'gastos-menores', dict(expense, importe='70.01'), 409)
    new = reopen_under_lock(cid, lambda: table(8))
    other = order(new, state='LISTO')
    card = charge(first, t1, other, 'TARJETA')
    paid = race([lambda: post(first,'cobros',card), lambda: post(second,'cobros',dict(card,turno_id=t2))])
    assert sql(cid, 'SELECT COUNT(DISTINCT medio) FROM cobros') == '4'
    void = dict(cobro_id=next(i for i in paid if i), motivo='Prueba')
    post(manager, 'cobros/anular', dict(void, motivo=' '), 422)
    post(manager, 'cobros/anular', void)
    post(manager, 'cobros/anular', void, 409)
    assert sql(cid, f'SELECT cerrada_en IS NOT NULL FROM cuentas WHERE id={other}') == '1'
    print('OK cuatro medios, concurrencia de cajeros, gastos una sola vez, efectivo insuficiente y anulación de cobro')

    pending = order(table(4))
    post(manager, 'cuentas/anular', cancel(pending), 409)
    oid = bill(manager, pending)['pedidos'][0]['id']
    cook.call('POST', f'cocina/pedidos/{oid}', dict(version=2, estado='LISTO'))
    post(manager, 'cuentas/anular', dict(cancel(pending),motivo='   '), 422)
    post(manager, 'cuentas/anular', cancel(pending))
    assert sql(cid, f'SELECT mesa_activa IS NULL AND anulada_en=cerrada_en FROM cuentas WHERE id={pending}') == '1'
    assert sql(cid, f'SELECT COUNT(*) FROM cobros WHERE cuenta_id={pending}') == '0'
    draft = table(6)
    order(draft, state='LISTO')
    old = charge(first, t1, draft['cuenta_id'])
    order(draft, send=False)
    post(first, 'cobros', old, 409)
    post(manager, 'cuentas/anular', cancel(draft['cuenta_id']))
    post(first, 'turnos/cerrar', dict(turno_id=t1, contado='1'), 422)
    post(first, 'turnos/cerrar', dict(turno_id=t1))
    post(manager, 'gastos-menores', expense, 409)
    post(second, 'turnos/cerrar', dict(turno_id=t2))
    assert not view(first)['turnos'] and not view(second)['turnos']
    print('OK anulación sin cobro, preparación, borrador, motivo, cierre y gasto tras cierre')


if __name__ == '__main__':
    with patch.object(stack_runner, 'test', test):
        stack_runner.main()
