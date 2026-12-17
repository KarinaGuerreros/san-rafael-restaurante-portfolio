"""Prueba de React en Firefox sin extensiones ni dependencias de red."""
import base64
import json
import os
import socket
import subprocess
import time


def browser(tmp, url, manager_key, password, output):
    output.mkdir(parents=True, exist_ok=True)
    profile = tmp/'menu-firefox'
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
        login('lucia.s', manager_key)
        wait('Parrilla personal')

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

        def count(n):
            for _ in range(30):
                if js('return document.querySelectorAll("tbody tr").length') == n:
                    return
                time.sleep(.1)
            raise AssertionError('Cantidad de filas inesperada')

        change('filtro', 'Parrillas')
        count(5)
        screen('01-carta')
        change('buscar', 'anticuchos')
        count(1)
        click('tbody .link')
        wait('Editar plato')
        fill('descripcion', 'Con papa y choclo')
        change('precio', '28,50')
        click('footer button:last-child')
        wait('Confirmar precio')
        screen('02-precio')
        click('footer button:last-child')
        wait('Artículo guardado.')
        wait('S/ 28,50')
        wait('Con papa y choclo')
        change('buscar', 'Anticuchos')
        count(1)
        click('.state')
        wait_for('.state.off:enabled')
        click('.state')
        wait_for('.state.on:enabled')
        click('.title button')
        wait('Fotografía opcional')
        fill('nombre', 'Filete de parrilla')
        fill('descripcion', 'Acompañado de ensalada fresca')
        change('categoria', 'Parrillas')
        change('precio', '36,90')
        screen('03-alta')
        # Archivo sintético local de 32 px, descartado con el entorno de prueba.
        js('''const canvas=document.createElement("canvas"); canvas.width=32; canvas.height=32;
               const input=document.querySelector('input[type=file]');
               canvas.toBlob(blob=>{
                 const transfer=new DataTransfer();
                 transfer.items.add(new File([blob], "temporal.png", {type:"image/png"}));
                 input.files=transfer.files;input.dispatchEvent(new Event('change',{bubbles:true}));
               })''')
        wait_for('dialog .photo img')
        click('footer button:last-child')
        wait('Filete de parrilla')
        wait('Acompañado de ensalada fresca')
        wait_for('tbody .article img')
        js('document.querySelector("tbody .article img").scrollIntoView()')
        time.sleep(.5)
        assert js('return document.querySelector("tbody .article img").naturalWidth===32')
        js('window.scrollTo(0,0)')
        click('.switcher button:last-child')
        wait('Porción de papas')
        screen('04-adicionales')
        click('.title button')
        fill('nombre', 'Ensalada adicional')
        fill('descripcion', 'Porción individual')
        change('precio', '6')
        click('footer button:last-child')
        wait('Ensalada adicional')
        wait('Porción individual')
        click('.switcher button:first-child')
        wait('Anticuchos')
        change('filtro', 'Parrillas')
        resize(500, 844)
        screen('05-movil')
        geometry = js("""const root=document.querySelector('#root');
            root.style.width='360px';
            const width=root.scrollWidth;
            root.style.width='';
            return width""")
        assert geometry <= 360, geometry
        click('.toggle')
        click('.profile button:last-child')
        wait('Iniciar sesión')
        resize(1024, 768)
        login('mateo.r', password)
        wait('Panel de Atención')
        click('.room-head button:first-of-type')
        wait('Anticuchos')
        change('filtro', 'Parrillas')
        count(6)
        wait('Con papa y choclo')
        assert js('return !document.querySelector("tbody button, .title button, nav")')
        screen('06-consulta')
        print('OK Firefox: filtros, búsqueda, alta, edición y confirmación, disponibilidad, adicionales y consulta')
    finally:
        proc.terminate()
        proc.wait(timeout=15)
