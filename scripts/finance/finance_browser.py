"""Flujo de Administrador y Gerente en Firefox con el marco móvil de ensayo."""
from unittest.mock import patch
from inventory_browser import browser, narrow_window


def change(page, selector, value):
    page.js("""const el=document.querySelector(arguments[0]);
        Object.getOwnPropertyDescriptor(Object.getPrototypeOf(el),'value').set.call(el,arguments[1]);
        el.dispatchEvent(new Event(el.tagName==='SELECT'?'change':'input',{bubbles:true}))""", selector, value)


def run(tmp, url, admin, password, output, prior):
    with patch('checkout_browser.subprocess.Popen', narrow_window), browser(
            tmp, url, 'admin', admin, output, 1366, 920) as b:
        b.press('Reportes')
        b.wait('265,48')
        b.press('Este mes')
        b.wait('Comparación semanal')
        change(b, '[name=desde]', prior)
        change(b, '[name=comparar]', 'mensual')
        b.press('Aplicar fechas')
        b.wait('303,67')
        b.screen('01-resumen')
        b.press('Categorías')
        b.wait('Servicios')
        change(b, '[name=nombre]', 'Alquiler')
        b.press('Registrar categoría')
        b.wait('Categoría registrada')
        b.wait('Alquiler')
        b.screen('02-categorias')
        b.press('Gastos')
        b.wait('Transporte')
        b.press('Registrar gasto')
        category = b.js("return [...document.querySelector('[name=categoria_id]').options].find(o=>o.text==='Alquiler').value")
        change(b, '[name=categoria_id]', category)
        change(b, '[name=concepto]', 'Alquiler del local')
        change(b, '[name=importe]', '850,50')
        change(b, '[name=codigo_comprobante]', 'A-0007')
        b.screen('03-registro')
        b.press('Guardar gasto')
        b.wait('Gasto registrado')
        b.wait('Alquiler del local')
        b.press('Pendientes')
        b.press('Editar')
        change(b, '[name=importe]', '850,75')
        b.press('Guardar cambios')
        b.wait('Gasto actualizado')
        b.wait('850,75')
        b.screen('04-gastos')
        b.press('Registrar pago')
        change(b, '[name=medio]', 'Transferencia')
        b.press('Revisar pago')
        b.screen('05-pago')
        b.press('Confirmar')
        b.wait('Pago registrado')
        b.wait('850,75')
        b.press('Pagados')
        b.screen('06-pagados')
        b.press('Reportes')
        b.wait('1116,23')
        change(b, '[name=reporte]', 'gastos')
        b.wait('Gastos del período')
        b.resize(390, 960)
        b.screen('07-gastos-movil')
    with patch('checkout_browser.subprocess.Popen', narrow_window), browser(
            tmp/'gerencia', url, 'lucia.m', password, output, 1366, 900) as b:
        b.press('Reportes')
        b.wait('Detalle por plato')
        assert b.js("return [...document.querySelector('[name=reporte]').options].map(o=>o.value)") == ['ventas','compras','ingresos']
        b.screen('08-ventas')
        change(b, '[name=reporte]', 'compras')
        b.wait('Documentos')
        change(b, '[name=proveedor]', 'Carnes')
        b.press('Aplicar fechas')
        b.wait('963,03')
        b.screen('09-compras')
        b.resize(390, 960)
        b.screen('10-gerencia-movil')
        assert b.js("return !document.body.innerText.includes('Gastos generales')")
    print('OK Firefox, administración, pagos, reportes por cargo, filtros y móvil')
