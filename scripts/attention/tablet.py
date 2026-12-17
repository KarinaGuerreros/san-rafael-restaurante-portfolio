"""Prueba de React en Firefox sin extensiones ni dependencias de red."""
import base64
import json
import os
import socket
import subprocess
import time


def browser(tmp, url, manager_key, password, output):
    output.mkdir(parents=True, exist_ok=True)
    profile = tmp/'tablet-firefox'
    profile.mkdir()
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

        def change(name, value):
            js("""const el=document.querySelector('[name="'+arguments[0]+'"]');
                if (el.tagName==='SELECT') {
                    el.value=arguments[1];
                    el.dispatchEvent(new Event('change', {bubbles:true}));
                } else {
                    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set.call(el,arguments[1]);
                    el.dispatchEvent(new Event('input', {bubbles:true}));
                }""", name, value)
            time.sleep(.2)

        def wait_for(selector):
            for _ in range(60):
                if js('return !!document.querySelector(arguments[0])', selector):
                    return
                time.sleep(.1)
            raise AssertionError((selector, js("return document.body.innerText.slice(-300)")))

        resize(1024, 768)
        command('Navigate', url=url)
        login('mateo.r', password)
        wait_for('[data-table="8"]')
        assert js('return document.querySelectorAll(".floor button").length') == 10
        screen('01-salon')
        click('.room-head button')
        wait('Anticuchos')
        assert js('return !document.querySelector("tbody button, .title button")')
        click('.return-room button')
        wait_for('[data-table="8"]')
        click('[data-table="8"]')
        wait('¿Abrir mesa 08?')
        click('dialog footer button:last-child')
        wait('Nuevo pedido')
        start = js('return document.querySelector(".elapsed").textContent')
        for _ in range(30):
            if start != js('return document.querySelector(".elapsed").textContent'):
                break
            time.sleep(.1)
        assert start != js('return document.querySelector(".elapsed").textContent')
        click('.pair button')
        wait_for('[aria-label="Añadir Anticuchos"]')
        click('[aria-label="Añadir Anticuchos"]')
        click('[aria-label="Añadir Porción de papas"]')
        change('observacion', 'Carne a término medio')
        wait('S/ 31,50')
        screen('02-pedido')
        wait_for('.basket > button:enabled')
        click('.basket > button')
        wait('Enviar a Cocina')
        click('dialog footer button:first-child')
        wait_for('[aria-label="Aumentar Anticuchos"]')
        click('[aria-label="Aumentar Anticuchos"]')
        wait('S/ 57,50')
        wait_for('.basket > button:enabled')
        click('.basket > button')
        wait('Enviar a Cocina')
        screen('03-confirmacion')
        click('dialog footer button:last-child')
        wait('enviado a Cocina.')
        wait('En preparación')
        assert js('return !document.querySelector(".sheet button")')
        click('.pair button')
        wait_for('[aria-label="Añadir Anticuchos"]')
        click('[aria-label="Añadir Anticuchos"]')
        wait_for('.basket > button:enabled')
        click('.basket > button')
        wait('Enviar a Cocina')
        click('dialog footer button:last-child')
        wait('S/ 83,50')
        resize(768, 1024)
        screen('04-cuenta')
        click('.attention > .link')
        wait('Mis mesas')
        click('.room-head button:nth-of-type(2)')
        wait_for('[aria-label="Añadir Anticuchos"]')
        click('[aria-label="Añadir Anticuchos"]')
        screen('05-recojo')
        wait_for('.basket > button:enabled')
        click('.basket > button')
        wait('Enviar a Cocina')
        click('dialog footer button:last-child')
        wait('enviado a Cocina.')
        click('.attention > .link')
        wait('Mis mesas')
        click('.room-head button:last-child')
        wait('Nuevo delivery')
        fill('nombre_entrega', 'Rosa M.')
        fill('telefono', '000000000')
        fill('direccion', 'Dirección de prueba')
        screen('06-delivery')
        click('.delivery button')
        wait_for('[aria-label="Añadir Anticuchos"]')
        click('[aria-label="Añadir Anticuchos"]')
        wait_for('.basket > button:enabled')
        click('.basket > button')
        wait('Enviar a Cocina')
        click('dialog footer button:last-child')
        wait('enviado a Cocina.')
        wait('Dirección de prueba')
        print('OK Firefox: salón, cronómetro, carta, edición, dos pedidos, recojo y delivery')
    finally:
        proc.terminate()
        proc.wait(timeout=15)
