"""Flujo real de Gerencia en Firefox sobre el servidor de ensayo."""
from checkout_browser import browser


def run(tmp, url, password, output, expiry):
    with browser(tmp, url, 'lucia.m', password, output, 1366, 900) as b:
        def change(selector, value):
            b.js("""const el=document.querySelector(arguments[0]);
                Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el),'value').set.call(el,arguments[1]);
                el.dispatchEvent(new Event(el.tagName==='SELECT'?'change':'input',{bubbles:true}))""",
                 selector, value)

        b.press('Compras')
        b.wait('Carnes del Valle')
        b.press('Lista diaria')
        b.wait('12,000')
        b.click('.purchases input[type=checkbox]')
        b.screen('01-lista')
        b.press('Usar selección en compra')
        b.wait('Total manual')
        for name, value in [('proveedor', 'Carnes del Valle'), ('cantidad', '10'), ('precio', '32,1234'),
                            ('importe', '319,99'), ('total', '321,01')]:
            change(f'[name={name}]', value)
        b.screen('02-compra')
        b.press('Guardar compra')
        b.wait('Posible compra duplicada')
        b.screen('06-coincidencia')
        b.click('dialog .outline')
        change('[name=proveedor]', 'Mercado Central')
        b.press('Guardar compra')
        b.wait('Compra registrada')
        b.wait('Mercado Central')
        b.click('summary')
        b.wait('Registrar desembolso')
        change('details[open] [name=importe]', '321,01')
        change('details[open] [name=medio]', 'EFECTIVO')
        b.screen('03-pago')
        b.press('Registrar desembolso')
        b.press('Confirmar')
        b.wait('Desembolso registrado')
        b.press('Recepción')
        b.wait('Mercado Central')
        b.click('.purchases input[type=checkbox]')
        change('[name=recibida]', '9')
        change('[name=aceptada]', '7')
        b.wait('Motivo de devolución')
        change('[name^=falta]', 'Falta 1 kg en la entrega')
        change('[name^=motivo]', 'Producto en mal estado')
        change('[name^=vence]', expiry)
        b.wait('7,000 kg')
        b.screen('04-recepcion')
        b.resize(390, 844)
        b.js("document.querySelector('[name=recibida]').scrollIntoView()")
        b.screen('05-movil')
        print('OK Firefox, transcripción de importes, recepción y vista móvil')
        b.press('Confirmar recepción')
        b.press('Confirmar')
        b.wait('Recepción confirmada')
