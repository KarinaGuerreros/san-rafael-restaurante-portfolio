"""Prueba de React en Firefox sin extensiones ni dependencias de red."""
import base64
import json
import os
import socket
import subprocess
import time


def browser(tmp, url, secret, password, manager_key, output):
    output.mkdir(parents=True, exist_ok=True)
    profile = tmp/'firefox'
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

        resize(1280, 800)
        command('Navigate', url=url)
        wait('LAN activa')
        screen('01-acceso')
        login('admin', secret)
        wait('Gestionar')
        click('nav button')
        screen('02-usuarios')
        click('.title button')
        wait('Nueva contraseña')
        screen('03-alta')
        fill('nombre', 'Daniel M.')
        fill('login', 'daniel.m')
        fill('cargo', 'ATENCION')
        fill('password', password)
        fill('confirm', password+'x')
        click('footer button:last-child')
        wait('Las contraseñas no coinciden')
        fill('confirm', password)
        click('footer button:last-child')
        wait('Daniel M.')
        click('tbody tr:last-child button')
        wait('Gestionar usuario')
        screen('04-gestion')
        fill('nombre', 'Daniel T.')
        click('footer button:last-child')
        wait('Daniel T.')
        click('tbody tr:last-child button')
        click('.options button:last-child')
        wait('Desactivar a Daniel T.')
        click('footer button:last-child')
        wait('Inactivo')
        resize(390, 844)
        assert js('return document.querySelector("header img").getBoundingClientRect().right <= document.querySelector("header h1").getBoundingClientRect().left')
        screen('05-movil')
        # Firefox impone 500 px de ventana. Probar también el contenedor móvil a 360 px.
        geometry = js('''const root=document.querySelector('#root');
            root.style.width='360px';
            const dims=[root.clientWidth, root.scrollWidth,
              document.querySelector('header img').getBoundingClientRect().right,
              document.querySelector('header h1').getBoundingClientRect().left];
            root.style.width='';
            return dims''')
        assert geometry[0] == 360 and geometry[1] <= 360 and geometry[2] < geometry[3], geometry
        click('.toggle')
        click('.profile button:last-child')
        wait('Iniciar sesión')
        wait('LAN activa')
        screen('06-acceso-movil')
        resize(1280, 800)
        login('cocina', password)
        wait('Pantalla de uso compartido')
        screen('07-cocina')
        click('.profile button:first-of-type')
        wait('Iniciar sesión')
        for name, role in [('elena.r','Cajero'), ('mateo.r','Atención')]:
            login(name, password)
            wait('Panel de '+role)
            assert js('return !document.querySelector("nav")')
            screen('08-caja' if name=='elena.r' else '09-atencion')
            click('.profile button:last-child')
            wait('Iniciar sesión')
        login('lucia.s', manager_key)
        wait('Panel de Gerente')
        resize(768, 1024)
        screen('10-gerencia')
        print('OK React, navegación, formularios, validación, vistas adaptables y bloqueo manual')
    finally:
        proc.terminate()
        proc.wait(timeout=15)
