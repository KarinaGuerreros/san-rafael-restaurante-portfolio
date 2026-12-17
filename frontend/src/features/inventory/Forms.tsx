import { useRef, useState } from 'react'
import { categories, date, format, scaled, show, storage, units, type Product, type Save, type Stock } from './api'

export const options = (labels: Record<string, string>) =>
  Object.entries(labels).map(([key, name]) => <option key={key} value={key}>{name}</option>)

type Actions = { save: Save; back: () => void }

export function ProductForm({ product, save, back }: Actions & { product?: Product }) {
  const [category, choose] = useState<string>(product?.categoria ?? '')
  const fixed = !!product || category === 'CARNES'
  const unit = product?.unidad ?? (category === 'CARNES' ? 'KG' : '')
  return <form className="sheet" onSubmit={event => {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    const fields = { nombre: data.get('nombre'), unidad: unit || data.get('unidad'), categoria: category,
      clasificacion: data.get('clasificacion') }
    if (product) save('/productos/' + product.id, { ...fields, revision: product.revision }, 'Producto actualizado')
    else save('/productos', fields, 'Producto registrado')
  }}>
    <label>Nombre del producto<input name="nombre" defaultValue={product?.nombre} required maxLength={120} pattern=".*\S.*" /></label>
    <div className="pair">
      <label>Categoría<select name="categoria" value={category} required onChange={e => choose(e.target.value)}>
        <option value="">Seleccionar</option>{options(categories)}</select></label>
      <label>Unidad de medida<select key={unit} name="unidad" required disabled={fixed} defaultValue={unit}>
        <option value="">Seleccionar</option>{options({ KG: 'Kilogramos', LITRO: 'Litros', UNIDAD: 'Unidades', PAQUETE: 'Paquetes', CAJA: 'Cajas' })}
      </select></label>
    </div>
    <label>Almacenamiento<select name="clasificacion" required defaultValue={product?.clasificacion ?? ''}>
      <option value="">Seleccionar</option>{options(storage)}</select></label>
    <p>La unidad queda fija al registrar. Las carnes se controlan en kg.</p>
    <div className="buttons"><button type="button" className="outline" onClick={back}>Volver</button>
      <button>Guardar producto</button></div>
  </form>
}

export function Withdrawal({ stock, selected, delivery, save, back }: Actions & {
  stock: Stock; selected?: Product; delivery: boolean
}) {
  const [id, select] = useState(selected?.id)
  const [kind, setKind] = useState(delivery ? 'ENTREGA_COCINA' : selected?.vencido !== '0.000' && selected ? 'VENCIDO' : 'MALOGRADO')
  const [input, type] = useState('')
  const [reason, setReason] = useState('')
  const dialog = useRef<HTMLDialogElement>(null)
  const product = stock.productos.find(p => p.id === id)
  const expired = kind === 'VENCIDO'
  const unit = product ? units[product.unidad] : ''
  const available = scaled((expired ? product?.vencido : product?.disponible) ?? '0')
  const value = input.replace(',', '.')
  const amount = /^(0|[1-9][0-9]{0,10})(\.[0-9]{1,3})?$/.test(value) ? scaled(value) : 0n
  const valid = amount > 0n && (product?.unidad === 'KG' || product?.unidad === 'LITRO' || amount % 1000n === 0n)
  let left = amount
  const plan = product?.entradas.filter(e => e.vencida === expired).map(entry => {
    const balance = scaled(entry.restante)
    const take = balance < left ? balance : left
    left -= take
    return { entry, take }
  }) ?? []
  const action = delivery ? 'Confirmar entrega' : 'Confirmar baja'
  return <form onSubmit={event => { event.preventDefault(); dialog.current?.showModal() }}>
    <section className="sheet">
      <label>Producto<select value={id ?? ''} required onChange={e => { select(+e.target.value); type(''); setReason('') }}>
        <option value="">Seleccionar</option>
        {stock.productos.map(p => <option key={p.id} value={p.id}>{p.nombre} · {units[p.unidad]}</option>)}
      </select></label>
      {!delivery && <div className="pair">
        <label>Causa<select name="causa" value={kind} onChange={e => { setKind(e.target.value); type('') }}>
          <option value="VENCIDO">Vencido</option><option value="MALOGRADO">Malogrado</option></select></label>
        <label>Fecha de registro · Lima<input readOnly value={date(stock.fecha)} /></label>
      </div>}
      {product && <>
        <div className="balance"><span>{storage[product.clasificacion]} · {expired ? 'Vencido por retirar' : 'Disponible'}</span>
          <b>{format(available)} {unit}</b></div>
        <label>Cantidad a {delivery ? 'entregar' : 'retirar'} ({unit})
          <input name="cantidad" required inputMode="decimal" value={input} onChange={e => type(e.target.value)} /></label>
        {!delivery && <label>Motivo<input name="motivo" required maxLength={255} value={reason} onChange={e => setReason(e.target.value)} /></label>}
        {input && !valid && <p role="alert">Usa una cantidad positiva en {unit}. Solo kg y litros admiten hasta tres decimales.</p>}
        {amount > available && <p role="alert">Solo quedan {format(available)} {unit}.</p>}
      </>}
    </section>
    {product && <section className="sheet">
      <small>Distribución de la salida</small>
      {!plan.length && <p>Sin entradas para esta operación.</p>}
      {plan.map(({ entry, take }) => <div key={entry.id} className="balance">
        <div>Entrada {date(entry.fecha)} · {show(entry.restante)} {unit}
          <p>{entry.vence_el ? 'Vence ' + date(entry.vence_el) : 'Sin vencimiento'}</p></div>
        <b>{format(take)} {unit}</b>
      </div>)}
      {valid && !left && <div className="balance good">Saldo tras la {delivery ? 'entrega' : 'baja'}
        <b>{format(available - amount)} {unit}</b></div>}
    </section>}
    <div className="buttons"><button type="button" className="outline" onClick={back}>Volver</button>
      <button disabled={!product || !valid || left > 0n || (!delivery && !reason.trim())}>Revisar {delivery ? 'entrega' : 'baja'}</button>
    </div>
    <dialog ref={dialog} aria-labelledby="confirm-inventory">
      <h2 id="confirm-inventory">{action}</h2>
      <p>{product?.nombre} · {format(amount)} {unit} · {delivery ? 'Cocina' : expired ? 'Vencido' : 'Malogrado'}</p>
      {!delivery && <p>{reason} · {date(stock.fecha)}</p>}
      <div className="buttons"><button type="button" className="outline" onClick={() => dialog.current?.close()}>Volver</button>
        <button type="button" onClick={() => {
          if (!product) return
          dialog.current?.close()
          save('/salidas', { producto_id: product.id, cantidad: value, tipo: kind, fecha: stock.fecha,
            revision: product.revision, ...(!delivery && { motivo: reason }) },
            (delivery ? 'Entrega confirmada' : 'Baja registrada') + ' · ' + product.nombre + ' · ' + format(amount) + ' ' + unit)
        }}>{action}</button></div>
    </dialog>
  </form>
}
