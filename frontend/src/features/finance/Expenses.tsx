import { useEffect, useRef, useState } from 'react'
import { date, display, panel, submit, types, verify, type Category, type Expense, type Panel } from './api'

type Save = (path: string, values: object, success: string) => void
type Mode = 'Lista' | 'Registrar gasto' | 'Editar gasto' | 'Registrar pago'
type Props = { actor: number; online: boolean; categories: boolean }

function Categories({ items, save }: { items: Category[]; save: Save }) {
  const [selected, select] = useState<Category>()
  return <>
    <form key={selected?.id ?? 'new'} className="paper controls" onSubmit={event => {
      event.preventDefault()
      const nombre = new FormData(event.currentTarget).get('nombre')
      if (selected) save('/categorias/' + selected.id, { nombre, revision: selected.revision }, 'Categoría actualizada')
      else save('/categorias', { nombre }, 'Categoría registrada')
    }}>
      <label>Nombre de categoría<input name="nombre" required maxLength={100} defaultValue={selected?.nombre} /></label>
      <button>{selected ? 'Guardar cambios' : 'Registrar categoría'}</button>
      {selected && <button type="button" className="link" onClick={() => select(undefined)}>Cancelar</button>}
    </form>
    <p>Al renombrar una categoría, también cambia el nombre visible en los gastos vinculados.</p>
    <table><thead><tr><th>Categoría</th><th>Acción</th></tr></thead><tbody>
      {items.map(c => <tr key={c.id}><td>{c.nombre}</td><td><button className="link" onClick={() => select(c)}>Editar</button></td></tr>)}
    </tbody></table>
  </>
}

function ExpenseForm({ data, expense, payment, save, back }: {
  data: Panel; expense?: Expense; payment: boolean; save: Save; back: () => void
}) {
  const [paid, setPaid] = useState(payment)
  const dialog = useRef<HTMLDialogElement>(null)
  const [review, setReview] = useState<{ fields: Record<string, unknown>; text: string }>()
  function send(fields: Record<string, unknown>) {
    if (!expense) save('', fields, 'Gasto registrado')
    else save('/' + expense.id + (payment ? '/pago' : ''), { ...fields, revision: expense.revision },
      payment ? 'Pago registrado' : 'Gasto actualizado')
  }
  return <form className="paper expense-form" onSubmit={event => {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    const fields: Record<string, unknown> = Object.fromEntries(form)
    if (!payment) {
      const [whole, decimals = ''] = String(fields.importe).replace(',', '.').split('.')
      fields.importe = whole + '.' + decimals.padEnd(2, '0')
      fields.categoria_id = Number(fields.categoria_id)
      if (!expense) fields.estado = paid ? 'PAGADO' : 'PENDIENTE'
    }
    if (!paid) return send(fields)
    const amount = display(expense?.importe ?? String(fields.importe))
    setReview({ fields, text: (expense?.concepto ?? fields.concepto) + ' · S/ ' + amount + ' · ' + date(String(fields.pagado_el)) + ' · ' + fields.medio })
    dialog.current?.showModal()
  }}>
    {payment && expense ? <div><small>Gasto pendiente · {expense.codigo_comprobante}</small>
      <h2>{expense.concepto} · S/ {display(expense.importe)}</h2></div> : <>
      <div className="pair">
        <label>Tipo<select name="tipo" defaultValue={expense?.tipo}>
          <option value="GENERAL">General</option><option value="EXTRAORDINARIO">Extraordinario</option>
        </select></label>
        <label>Categoría<select name="categoria_id" required defaultValue={expense?.categoria_id ?? ''}>
          <option value="">Seleccionar categoría</option>
          {data.categorias.map(c => <option value={c.id} key={c.id}>{c.nombre}</option>)}
        </select></label>
      </div>
      {!data.categorias.length && <p>Registra primero una categoría en Categorías.</p>}
      <label>Concepto<input name="concepto" maxLength={255} required defaultValue={expense?.concepto} /></label>
      <div className="trio">
        <label>Importe (S/)<input name="importe" inputMode="decimal" required pattern="(0|[1-9][0-9]{0,11})([.,][0-9]{1,2})?"
          placeholder="0,00" defaultValue={expense && display(expense.importe)} /></label>
        <label>Fecha<input name="fecha" type="date" required defaultValue={expense?.fecha ?? data.hoy} /></label>
        <label>Código de comprobante<input name="codigo_comprobante" required maxLength={64} defaultValue={expense?.codigo_comprobante} /></label>
      </div>
      {!expense && <div><small>Estado</small><div className="controls">
        <button type="button" aria-pressed={!paid} className={paid ? 'outline' : ''} onClick={() => setPaid(false)}>Pendiente</button>
        <button type="button" aria-pressed={paid} className={paid ? '' : 'outline'} onClick={() => setPaid(true)}>Pagado</button>
      </div></div>}
    </>}
    {paid && <div className="pair">
      <label>Fecha de pago<input type="date" name="pagado_el" required max={data.hoy} defaultValue={data.hoy} /></label>
      <label>Medio de pago<input name="medio" required maxLength={40} placeholder="Medio utilizado" /></label>
    </div>}
    <div className="controls end">
      <button className="outline" type="button" onClick={back}>Volver</button>
      <button>{payment ? 'Revisar pago' : expense ? 'Guardar cambios' : 'Guardar gasto'}</button>
    </div>
    <dialog ref={dialog} aria-labelledby="expense-review"><h2 id="expense-review">Confirmar pago</h2>
      <p>{review?.text}</p>
      <div className="controls end"><button type="button" className="outline" onClick={() => dialog.current?.close()}>Volver</button>
        <button type="button" onClick={() => { dialog.current?.close(); if (review) send(review.fields) }}>Confirmar</button></div>
    </dialog>
  </form>
}

export function Expenses({ actor, online, categories }: Props) {
  const [data, set] = useState<Panel>()
  const [state, filter] = useState('')
  const [mode, navigate] = useState<Mode>('Lista')
  const [selected, select] = useState<Expense>()
  const [error, fail] = useState('')
  const [notice, notify] = useState('')
  const [busy, working] = useState(false)
  const active = useRef(false)
  const [generation, reset] = useState(0)
  function go(next: Mode, row?: Expense) {
    select(row)
    navigate(next)
    fail('')
    notify('')
    window.scrollTo(0, 0)
  }
  async function load(action?: { path: string; values: object; success: string }, review = false) {
    if (active.current) return
    active.current = true
    working(true)
    fail('')
    try {
      if (action) {
        await submit(actor, action.path, action.values)
        go('Lista')
        filter('')
        notify(action.success)
        set(undefined)
      } else notify(await verify(actor, review))
      set(await panel())
      reset(n => n+1)
    } catch (e) { fail((e as Error).message) }
    finally { active.current = false; working(false) }
  }
  useEffect(() => { void load() }, [actor])
  const save: Save = (path, values, success) => void load({ path, values, success })
  const rows = data?.gastos.filter(g => !state || g.estado === state) ?? []
  return <>
    <div className="heading"><h1>{categories ? 'Categorías de gastos' : mode === 'Lista' ? 'Gastos' : mode}</h1>
      {mode === 'Lista' && <button className="link" disabled={busy || !online} onClick={() => load(undefined, true)}>Actualizar</button>}
    </div>
    {notice && <p role="status">{notice}</p>}
    {data && <fieldset disabled={busy || !online}>
      {categories ? <Categories key={generation} items={data.categorias} save={save} /> :
        mode !== 'Lista' ? <ExpenseForm data={data} expense={selected} payment={mode === 'Registrar pago'} save={save} back={() => go('Lista')} /> : <>
          <div className="controls">
            {['Todos','Pendientes','Pagados'].map((label, i) => {
              const value = ['', 'PENDIENTE','PAGADO'][i]
              return <button key={value} className={state === value ? '' : 'outline'} onClick={() => filter(value)}>{label}</button>
            })}
            <button className="push" onClick={() => go('Registrar gasto')}>Registrar gasto</button>
          </div>
          {!rows.length ? <p>No hay gastos para mostrar.</p> : <table>
            <thead><tr>{['Fecha','Concepto y código','Categoría y tipo','Importe','Estado y pago','Acciones'].map(h => <th key={h}>{h}</th>)}</tr></thead>
            <tbody>{rows.map(g => <tr key={g.id}>
              <td data-label="Fecha">{date(g.fecha)}</td><td data-label="Concepto"><div><b>{g.concepto}</b><p>{g.codigo_comprobante}</p></div></td>
              <td data-label="Categoría"><div>{data.categorias.find(c => c.id === g.categoria_id)?.nombre}<p>{types[g.tipo]}</p></div></td>
              <td data-label="Importe">S/ {display(g.importe)}</td>
              <td data-label="Estado"><div><span className={g.pagado_el ? 'badge on' : 'badge'}>{g.pagado_el ? 'Pagado' : 'Pendiente'}</span>
                {g.pagado_el && <p>{date(g.pagado_el)} · {g.medio}</p>}</div></td>
              <td>{g.estado === 'PENDIENTE' && g.tipo !== 'MENOR_CAJA' && <>
                <button className="link" onClick={() => go('Editar gasto', g)}>Editar</button>
                <button className="link" onClick={() => go('Registrar pago', g)}>Registrar pago</button></>}</td>
            </tr>)}</tbody></table>}
        </>}
    </fieldset>}
    {error && <p role="alert">{error}</p>}
  </>
}
