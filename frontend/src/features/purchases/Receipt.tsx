import { useState } from 'react'
import { decimal, qty, show, type Panel, type Save } from './api'

type Entry = { recibida: string; aceptada: string; clasificacion: string }
const units = (value: string) => {
  if (!new RegExp('^' + qty + '$').test(value)) return 0n
  const [whole, fraction = ''] = decimal(value).split('.')
  return BigInt(whole + fraction.padEnd(3, '0'))
}
function format(value: bigint) {
  const s = value.toString().padStart(4, '0')
  return s.slice(0, -3) + ',' + s.slice(-3)
}

export function Receipt({ panel, save }: { panel: Panel; save: Save }) {
  const [entries, set] = useState<Record<number, Entry>>({})
  const pending = panel.compras.flatMap(o => o.lineas.filter(l => !l.recepcion_id).map(l =>
    ({ ...l, order: o.id, date: o.fecha, product: panel.productos.find(p => p.id === l.producto_id)! })))
  const selected = pending.filter(l => entries[l.id])
  const totals = panel.productos.filter(p => selected.some(l => l.producto_id === p.id)).map(p => {
    const total = selected.filter(l => l.producto_id === p.id).reduce((sum, l) => sum + units(entries[l.id].aceptada), 0n)
    return p.nombre + ' · ' + format(total) + ' ' + p.unidad.toLowerCase()
  })
  return <form onSubmit={event => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const lineas = selected.map(({ id }) => ({
      linea_compra_id: id, recibida: decimal(entries[id].recibida), aceptada: decimal(entries[id].aceptada),
      clasificacion: entries[id].clasificacion, vence_el: data.get('vence'+id) || null,
      motivo_devolucion: data.get('motivo'+id), observacion_faltante: data.get('falta'+id),
    }))
    save('/recepciones', { lineas }, 'Recepción confirmada',
      'Se cerrarán las líneas seleccionadas. Ingreso al almacén · ' + totals.join(' · '))
  }}>
    <p>{pending.length ? 'Selecciona las líneas pendientes de recepción.' : 'No hay líneas pendientes de recepción.'}</p>
    {pending.map(({ id, order, date, product, proveedor, cantidad }) => {
      const entry = entries[id]
      const update = (patch: Partial<Entry>) => set({ ...entries, [id]: { ...entry, ...patch } })
      const unit = product.unidad.toLowerCase()
      const received = units(entry?.recibida ?? '')
      const accepted = units(entry?.aceptada ?? '')
      const missing = units(cantidad) - received
      const returned = received - accepted
      return <section className="paper" key={id}>
        <label className="check"><input type="checkbox" checked={!!entry} onChange={e => {
          const next = { ...entries }
          if (entry) delete next[id]
          else next[id] = { recibida: '', aceptada: '', clasificacion: product.clasificacion }
          set(next)
        }} />Compra {order} · {proveedor} · {date} · {product.nombre}</label>
        {entry && <>
          <div className="row">
            <div>Comprado ({unit})<h3>{show(cantidad)}</h3></div>
            <label>Recibido ({unit})<input required pattern={qty} inputMode="decimal" name="recibida"
              value={entry.recibida} onChange={e => update({ recibida: e.target.value })} /></label>
            <label>Aceptado ({unit})<input required pattern={qty} inputMode="decimal" name="aceptada"
              value={entry.aceptada} onChange={e => update({ aceptada: e.target.value })} /></label>
            <div>Devuelto ({unit})<h3>{entry.aceptada && returned >= 0n ? format(returned) : '—'}</h3></div>
          </div>
          {returned < 0n && <p role="alert">La cantidad aceptada supera la recibida.</p>}
          {entry.recibida && <p className="difference">Faltante · {format(missing > 0n ? missing : 0n)} {unit}</p>}
          <div className="row">
            {entry.recibida && missing > 0n && <label>Observación de faltante<input name={'falta'+id} maxLength={255} required /></label>}
            {entry.aceptada && returned > 0n && <label>Motivo de devolución<input name={'motivo'+id} maxLength={255} required /></label>}
          </div>
          <div className="row">
            <label>Vencimiento, si corresponde<input type="date" name={'vence'+id} /></label>
            <label>Clasificación del producto<select required value={entry.clasificacion} onChange={e => update({ clasificacion: e.target.value })}>
              <option value="REFRIGERADO">Refrigerado</option><option value="CONGELADO">Congelado</option><option value="SECO">Seco</option>
            </select></label>
          </div>
        </>}
      </section>
    })}
    {selected.length > 0 && <div className="row end">
      <div className="accepted">Ingreso al almacén
        {totals.map((total, i) => <div key={i}>{total}</div>)}
      </div>
      <button disabled={selected.some(l => units(entries[l.id].aceptada) > units(entries[l.id].recibida))}>Confirmar recepción</button>
    </div>}
  </form>
}
