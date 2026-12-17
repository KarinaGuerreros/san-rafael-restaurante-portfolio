"""Comprobación de Gerencia en Firefox y capturas del servidor aislado."""
from pathlib import Path
from subprocess import Popen
from unittest.mock import patch
from checkout_browser import browser


def narrow_window(args, **kwargs):
    # Solo el marco de Firefox en el perfil de ensayo. La vista web queda intacta.
    profile = Path(args[args.index('--profile') + 1])
    (profile/'chrome').mkdir()
    (profile/'chrome'/'userChrome.css').write_text(':root { min-width: 0 !important; }')
    with (profile/'user.js').open('a') as preferences:
        preferences.write('user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);\n')
    return Popen(args, **kwargs)


def run(tmp, url, password, output):
    with patch('checkout_browser.subprocess.Popen', narrow_window), browser(tmp, url, 'rosa.v', password, output, 1366, 900) as b:
        def change(selector, value):
            b.js("""const el=document.querySelector(arguments[0]);
                Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el),'value').set.call(el,arguments[1]);
                el.dispatchEvent(new Event(el.tagName==='SELECT'?'change':'input',{bubbles:true}))""",
                 selector, value)

        b.press('Inventario')
        b.wait('Costilla')
        b.wait('10,875 kg')
        b.screen('01-existencias')
        b.press('Vencimientos')
        b.wait('Vencido · No disponible')
        b.wait('En 7 días')
        b.wait('7,000 L')
        b.screen('02-vencimientos')
        b.press('Productos')
        b.press('Nuevo producto')
        change('[name=nombre]', 'Aceite vegetal')
        change('[name=categoria]', 'ABARROTES')
        change('[name=unidad]', 'LITRO')
        change('[name=clasificacion]', 'SECO')
        b.screen('03-producto')
        b.press('Guardar producto')
        b.wait('Producto registrado')
        b.wait('Aceite vegetal')
        change('[name=buscar]', 'aceite')
        change('.filters select', 'SECO')
        b.until("document.querySelectorAll('tbody tr').length===1")
        b.press('Editar')
        change('[name=nombre]', 'Aceite de girasol')
        b.press('Guardar producto')
        b.wait('Producto actualizado')
        b.wait('Aceite de girasol')
        b.press('Existencias')
        change('[name=buscar]', 'costilla')
        b.press('Entregar')
        change('[name=cantidad]', '7')
        b.wait('3,875 kg')
        b.screen('04-entrega')
        b.resize(390, 960)
        b.screen('05-entrega-movil')
        b.press('Revisar entrega')
        b.press('Confirmar entrega')
        b.wait('Entrega confirmada')
        b.wait('3,875 kg')
        change('[name=buscar]', 'costilla')
        b.screen('06-saldo')
        b.press('Baja')
        b.wait('Vencido por retirar')
        change('[name=cantidad]', '2')
        change('[name=motivo]', 'Vencimiento verificado en el envase')
        b.press('Revisar baja')
        b.screen('07-baja')
        b.press('Confirmar baja')
        b.wait('Baja registrada')
        print('OK Firefox, búsqueda, filtro, alta, edición, distribución y baja')
