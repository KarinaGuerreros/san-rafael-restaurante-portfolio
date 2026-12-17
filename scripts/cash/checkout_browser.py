"""Prueba de React en Firefox sin extensiones ni dependencias de red."""
import base64
import json
import os
import socket
import subprocess
import time


from contextlib import contextmanager
from types import SimpleNamespace


@contextmanager
def browser(tmp, url, role, password, output, width, height):
    output.mkdir(parents=True, exist_ok=True)
    profile = tmp/('firefox-'+role)
    profile.mkdir(parents=True)
    with socket.socket() as local:
        local.bind(('127.0.0.1', 0))
        port = local.getsockname()[1]
    (profile/'user.js').write_text(f'user_pref("marionette.port", {port});\n'
        'user_pref("remote.active-protocols", 1);\n'
        'user_pref("signon.rememberSignons", false);\n'
        'user_pref("browser.shell.checkDefaultBrowser", false);\n')
    proc = subprocess.Popen(['firefox', '--headless', '--no-remote', '--profile', str(profile),
                             '--marionette', 'about:blank'], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, env=dict(os.environ, MOZ_HEADLESS='1'))
    try:
        for _ in range(120):
            try:
                sock = socket.create_connection(('127.0.0.1', port), 15)
                break
            except OSError:
                time.sleep(.15)
        else:
            raise RuntimeError('Firefox no inició')
        file = sock.makefile('rb')

        def read():
            size = b''
            while (v := file.read(1)) != b':':
                if not v:
                    raise EOFError
                size += v
            return json.loads(file.read(int(size)))

        read()
        seq = 0

        def command(name, **args):
            nonlocal seq
            seq += 1
            payload = json.dumps([0, seq, 'WebDriver:'+name, args]).encode()
            sock.sendall(str(len(payload)).encode()+b':'+payload)
            _, _, error, result = read()
            if error:
                raise RuntimeError((name, error['error'], error['message'][:100]))
            return result.get('value') if isinstance(result, dict) else result

        command('NewSession', capabilities={'alwaysMatch': {'acceptInsecureCerts': True}},
                acceptInsecureCerts=True)

        def js(code, *args):
            return command('ExecuteScript', script=code, args=list(args), newSandbox=True,
                           sandbox='default', line=1, filename='access.js')

        def wait(text):
            for _ in range(80):
                if js('return document.body.innerText.includes(arguments[0])', text):
                    return
                time.sleep(.12)
            raise RuntimeError((text, js('return document.body.innerText.slice(0,180)')))

        def fill(field, value):
            js("""const el=document.querySelector('[name="'+arguments[0]+'"]');
                  el.value=arguments[1]; el.dispatchEvent(new Event('input',{bubbles:true}))""", field, value)

        def click(selector):
            js('document.querySelector(arguments[0]).click()', selector)

        def screen(name):
            time.sleep(.25)
            assert js('return document.documentElement.scrollWidth<=innerWidth'), name
            data = command('TakeScreenshot', full=False)
            (output/(name+'.png')).write_bytes(base64.b64decode(data))

        def resize(width, height):
            command('SetWindowRect', width=width, height=height)
            dy = js('return outerHeight-innerHeight')
            dx = js('return outerWidth-innerWidth')
            command('SetWindowRect', width=width+dx, height=height+dy)
            time.sleep(.3)
            print('Ventana', js('return [innerWidth,innerHeight]'))

        def login(name, key):
            wait('Iniciar sesión')
            wait('LAN activa')
            fill('login', name)
            fill('password', key)
            click('form button')


        def until(condition, timeout=12):
            deadline = time.monotonic() + timeout
            while time.monotonic() < deadline:
                if js('return '+condition):
                    return
                time.sleep(.1)
            raise AssertionError((condition, js('return document.body.innerText.slice(0,500)')))

        resize(width, height)
        command('Navigate', url=url)
        login(role, password)
        def press(text):
            until("Array.from(document.querySelectorAll('button')).some(b=>b.textContent.trim()==="+json.dumps(text)+"&&!b.disabled)")
            js("Array.from(document.querySelectorAll('button')).find(b=>b.textContent.trim()===arguments[0]).click()", text)

        def thermal():
            pdf = command('Print', page={'width': 8, 'height': 24},
                          margin={'top': .3, 'bottom': .3, 'left': .3, 'right': .3})
            raw = base64.b64decode(pdf)
            text = subprocess.check_output(['pdftotext', '-', '-'], input=raw).decode()
            for part in ['SAN RAFAEL', 'Mesa 08', '60,00', 'Parrilla personal', 'Porción de papas']:
                assert part in text, text
            assert 'Cancelar' not in text and 'Medio de pago' not in text and 'Cancelado' not in text
            (output/'cuenta-80mm.pdf').write_bytes(raw)
            print('OK impresión real Firefox PDF térmico de 80 mm')

        yield SimpleNamespace(js=js, fill=fill, click=click, press=press, wait=wait, screen=screen,
                              resize=resize, until=until, thermal=thermal)
    finally:
        proc.terminate()
        proc.wait(timeout=15)


def walkthrough(tmp, url, password, output, aid, takeaway):
    with browser(tmp, url, 'elena.r', password, output, 1366, 820) as page:
        page.wait('Abrir turno')
        page.fill('dinero_inicial', '100,00')
        page.screen('01-apertura')
        page.press('Confirmar apertura')
        page.wait('Cuentas por cobrar')
        page.click(f'[data-bill="{aid}"]')
        page.click('[value="EFECTIVO"]')
        page.wait('Revisar cobro · S/ 60,00')
        page.screen('02-caja')
        page.thermal()
        page.press('Completar')
        page.press('Factura')
        page.fill('ruc', '00000000001')
        page.fill('razon_social', 'Empresa de prueba')
        page.screen('03-factura')
        page.press('Guardar referencia')
        page.wait('Referencia guardada')
        page.click('[value="EFECTIVO"]')
        page.press('Revisar cobro · S/ 60,00')
        page.wait('Confirma solo si recibiste')
        page.screen('04-confirmacion')
        page.press('Confirmar cobro')
        page.wait('Cobro registrado')
        page.press('Operaciones del turno')
        page.wait('Confirmado')
        page.press('Comprobante externo')
        page.fill('numero', 'F001-00001')
        page.press('Guardar referencia')
        page.wait('Referencia guardada')
        page.press('‹ Cuentas por cobrar')
        page.press('Cerrar turno')
        page.wait('¿Cerrar el turno 1?')
        page.screen('05-cierre')
        page.click('dialog .accept')
        page.wait('Quedan cuentas por cobrar')
        page.resize(1024, 768)
        page.screen('06-bloqueo')
        page.click('.bill-list [data-bill]:nth-child(2)')
        page.click('[value="YAPE"]')
        page.press('Revisar cobro · S/ 24,50')
        page.press('Confirmar cobro')
        page.wait('Cobro registrado')
    with browser(tmp, url, 'lucia.m', password, output, 1280, 900) as page:
        page.press('Gastos menores y anulaciones')
        page.wait('Gasto menor de caja')
        for name, value in [('categoria', 'Movilidad'), ('concepto', 'Transporte'),
                            ('importe', '20,00'), ('codigo_comprobante', 'T-001')]:
            page.fill(name, value)
        page.screen('07-gasto')
        page.press('Revisar gasto')
        page.press('Registrar gasto')
        page.wait('Gasto menor registrado')
        page.press('Anulaciones')
        page.wait('Cuentas sin pago')
        page.press('Revisar cuenta')
        page.until('!!document.querySelector("[name=motivo]")')
        page.fill('motivo', 'Solicitud de prueba')
        page.press('Revisar anulación')
        page.wait('¿Anular cuenta')
        page.screen('08-anulacion')
        page.press('Anular cuenta')
        page.wait('Cuenta anulada')
    with browser(tmp/'close', url, 'elena.r', password, output, 1280, 800) as page:
        page.wait('No hay cuentas por cobrar')
        page.press('Operaciones del turno')
        page.wait('Transporte')
        page.screen('09-operaciones')
        page.press('‹ Cuentas por cobrar')
        page.press('Cerrar turno')
        page.wait('¿Cerrar el turno 1?')
        page.click('dialog .accept')
        page.wait('Turno cerrado')
        page.wait('Abrir turno')
        print('OK apertura, cobros, comprobante, bloqueo de cierre, gasto, anulación y cierre en Firefox')
