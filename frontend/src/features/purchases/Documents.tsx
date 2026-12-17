import { useState } from 'react'
import { decimal, money, price, qty, show, type Need, type Order, type Panel, type Product, type Save } from './api'

type Props = { panel: Panel; save: Save }
function ProductFields({ products, line, linked }: { products: Product[]; line?: Need; linked?: boolean }) {
  const [id, select] = useState(line?.producto_id)
  const unit = products.find(p => p.id === id)?.unidad.toLowerCase()
  return <>
    <label>{linked ? "Producto de lista diaria" : "Producto"}<select name="producto" required defaultValue={id ?? ''} onChange={e => select(+e.target.value)}>
      {!linked && <option value="">Seleccionar</option>}
      {products.filter(p => !linked || p.id === id).map(p => <option key={p.id} value={p.id}>{p.nombre}</option>)}
    </select></label>
    <label>Cantidad {unit && '(' + unit + ')'}<input name="cantidad" inputMode="decimal" required pattern={qty}
      defaultValue={line && show(line.cantidad)} /></label>
  </>
}

export function Needs({ panel, save, useList }: Props & { useList: (lines: Need[]) => void }) {
  const [edit, setEdit] = useState<Need>()
  const [selected, select] = useState<number[]>([])
  return <>
    <form key={edit?.id ?? 0} className="paper row" onSubmit={event => {
      event.preventDefault()
      const data = new FormData(event.currentTarget)
      save('/necesidades', { fecha: panel.fecha, producto_id: Number(data.get('producto')),
        cantidad: decimal(String(data.get('cantidad'))),
        ...(edit && { id: edit.id, anterior: edit.producto_id + '/' + edit.cantidad }) }, 'Lista actualizada')
    }}>
      <ProductFields products={panel.productos} line={edit} />
      <button>{edit ? 'Guardar cambios' : 'Añadir producto'}</button>
      {edit && <button type="button" className="link" onClick={() => setEdit(undefined)}>Cancelar</button>}
    </form>
    {!panel.necesidades.length && <p>Sin necesidades disponibles para esta fecha.</p>}
    {panel.necesidades.map(n => {
      const p = panel.productos.find(p => p.id === n.producto_id)!
      return <div className="paper row" key={n.id}>
        <label className="check"><input type="checkbox" checked={selected.includes(n.id)}
          onChange={e => select(e.target.checked ? [...selected, n.id] : selected.filter(i => i !== n.id))} />
          {p.nombre} · {show(n.cantidad)} {p.unidad.toLowerCase()}</label>
        <button className="link" onClick={() => setEdit(n)}>Editar</button>
      </div>
    })}
    {!!selected.length && <button onClick={() => useList(panel.necesidades.filter(n => selected.includes(n.id)))}>
      Usar selección en compra</button>}
  </>
}

export function Document({ panel, save, order, initial, manager, back }: Props & {
  order?: Order; initial: Need[]; manager: boolean; back: () => void
}) {
  const [rows, setRows] = useState<(Need | undefined)[]>(order?.lineas ?? (initial.length ? initial : [undefined]))
  const [supplier, setSupplier] = useState(order?.lineas[0].proveedor ?? '')
  const [basic, setBasic] = useState(!manager)
  return <form onSubmit={event => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const field = (key: string, i = 0) => decimal(String(data.getAll(key)[i]))
    const lineas = rows.map((need, i) => ({
      ...(!order && need && { necesidad_id: need.id, origen: panel.fecha + '/' + need.cantidad }),
      ...(order ? { id: order.lineas[i].id } : { producto_id: Number(field('producto', i)), cantidad: field('cantidad', i) }),
      ...(!basic && { precio_manual: field('precio', i), importe_manual: field('importe', i) }),
    }))
    save(order ? '/importes' : '', {
      ...(order ? { compra_id: order.id } : { proveedor: supplier, fecha: data.get('fecha') }),
      lineas, ...(!basic && { total_manual: field('total') }),
    }, order ? 'Importes guardados' : 'Compra registrada')
  }}>
    <div className="row">
      <label>Fecha del documento<input type="date" name="fecha" required readOnly={!!order} defaultValue={order?.fecha ?? panel.fecha} /></label>
      <div>Un documento y un proveedor por compra.
        {manager && <p>Transcribe los importes tal como aparecen en el documento.</p>}</div>
      <span className="badge">Pendiente de pago</span>
    </div>
    <section className="paper">
      {rows.map((line, i) => <div className="row item" key={i}>
        {order && line ? <div><b>{panel.productos.find(p => p.id === line.producto_id)?.nombre}</b>
          <p>{show(line.cantidad)} {panel.productos.find(p => p.id === line.producto_id)?.unidad}</p></div> :
          <ProductFields products={panel.productos} line={line} linked={!!line} />}
        <label className="supplier">Proveedor<input required name="proveedor" maxLength={160} value={supplier}
          readOnly={!!order || i > 0} onChange={e => setSupplier(e.target.value)} /></label>
        {manager && <>
          <label>P. unitario (S/)<input name="precio" inputMode="decimal" pattern={price} required={!basic} disabled={basic} /></label>
          <label>Importe (S/)<input name="importe" inputMode="decimal" pattern={money} required={!basic} disabled={basic} /></label>
        </>}
      </div>)}
      {!order && <>
        <button type="button" className="outline" onClick={() => setRows([...rows, undefined])}>+ Añadir línea</button>
        {rows.length > 1 && <button type="button" className="link" onClick={() => setRows(rows.slice(0, -1))}>Quitar última</button>}
      </>}
    </section>
    {manager && <div className="row end">
      {!order && <label className="check"><input type="checkbox" checked={basic}
        onChange={e => setBasic(e.target.checked)} />Transcribir importes después</label>}
      <label>Total manual (S/)<input name="total" inputMode="decimal" required={!basic} disabled={basic} pattern={money} /></label>
    </div>}
    <div className="row end"><button type="button" className="outline" onClick={back}>Volver</button>
      <button>{order ? 'Guardar importes' : 'Guardar compra'}</button></div>
  </form>
}

export function Orders({ panel, save, manager, complete }: Props & { manager: boolean; complete: (o: Order) => void }) {
  return <>
    <p>Documentos de la fecha y compras pendientes</p>
    {!panel.compras.length && <p>Sin compras para mostrar.</p>}
    {panel.compras.map(o => <details key={o.id} className="paper">
      <summary>Compra {o.id} · {o.lineas[0].proveedor} · {o.fecha} · {o.total_manual ? 'S/ ' + show(o.total_manual) : 'Sin registrar'}
        {' '}<span className={o.pagada_en ? 'badge on' : 'badge'}>{o.pagada_en ? 'Pagada' : 'Pendiente de pago'}</span></summary>
      {o.lineas.map(l => {
        const p = panel.productos.find(p => p.id === l.producto_id)!
        return <section key={l.id}>
          <h3>{p.nombre} · {show(l.cantidad)} {p.unidad.toLowerCase()}</h3>
          <p>{l.necesidad_id && `Necesidad ${l.necesidad_id} · `}{l.proveedor} · {l.precio_manual && l.importe_manual
            ? 'Precio S/ ' + show(l.precio_manual) + ' · Importe S/ ' + show(l.importe_manual) : 'Importes sin registrar'}</p>
          {l.recepcion_id && <p>Recepción {l.recepcion_id} · Recibido {show(l.recibida!)} · Aceptado {show(l.aceptada!)}
            {' · '}Devuelto {show(l.devuelta!)} {l.motivo_devolucion} · Faltante {show(l.faltante!)} {l.observacion_faltante}
            {l.vence_el && ' · Vence ' + l.vence_el} · {p.clasificacion}</p>}
        </section>
      })}
      {o.pagada_en ? <p>Desembolso · {o.pagada_en} · {o.medio} · S/ {show(o.total_manual!)}</p> : manager &&
        (o.total_manual === null ? <button onClick={() => complete(o)}>Registrar importes</button> :
        <form className="row" onSubmit={event => {
          event.preventDefault()
          const data = new FormData(event.currentTarget)
          const importe = decimal(String(data.get('importe')))
          save('/pagos', { compra_id: o.id, importe, fecha: data.get('fecha'), medio: data.get('medio') },
            'Desembolso registrado', 'Compra ' + o.id + ' · ' + o.lineas[0].proveedor + ' · S/ ' + show(importe) + ' · ' + data.get('medio'))
        }}>
          <label>Fecha del pago<input name="fecha" type="date" required max={panel.hoy} defaultValue={panel.hoy} /></label>
          <label>Importe pagado (S/)<input name="importe" required inputMode="decimal" pattern={money} /></label>
          <label>Medio<select name="medio" required defaultValue=""><option value="">Seleccionar</option>
            <option value="EFECTIVO">Efectivo</option><option value="TRANSFERENCIA">Transferencia</option></select></label>
          <button>Registrar desembolso</button>
        </form>)}
    </details>)}
  </>
}
