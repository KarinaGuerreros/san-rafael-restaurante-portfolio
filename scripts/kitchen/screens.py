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
        until('!!document.querySelector(".kitchen, .attention")')
        until('!document.querySelector(".k-warning")', 25)
        yield SimpleNamespace(js=js, wait=wait, until=until, click=click, screen=screen, resize=resize)
    finally:
        proc.terminate()
        proc.wait(timeout=15)
