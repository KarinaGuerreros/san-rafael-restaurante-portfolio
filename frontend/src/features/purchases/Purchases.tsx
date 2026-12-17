import { useEffect, useRef, useState } from 'react'
import { DuplicateReview, panel, submit, verify, type Need, type Order, type Panel } from './api'
import { Document, Needs, Orders } from './Documents'
import { Receipt } from './Receipt'
import './purchases.css'

type Action = { path: string; body: object; success: string; review?: string }
type Page = 'Compras' | 'Lista diaria' | 'Registrar compra' | 'Recepción' | 'Registrar importes'
type Props = { actor: number; manager: boolean; online: boolean; back: () => void }

export function Purchases({ actor, manager, online, back }: Props) {
  const [page, go] = useState<Page>('Compras')
  const [data, set] = useState<Panel>()
  const [order, complete] = useState<Order>()
  const [initial, setInitial] = useState<Need[]>([])
  const [busy, working] = useState(false)
  const [error, fail] = useState('')
  const [message, notify] = useState('')
  const [pending, ask] = useState<Action>()
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { if (pending) dialog.current?.showModal() }, [pending])
  const active = useRef(false)

  function navigate(next: Page, lines: Need[] = [], document?: Order) {
    go(next)
    setInitial(lines)
    complete(document)
    notify('')
    fail('')
    window.scrollTo(0, 0)
  }

  async function load(date = '', action?: Action) {
    if (active.current) return
    active.current = true
    working(true)
    fail('')
    notify('')
    try {
      if (action) {
        const id = await submit(actor, action.path, action.body)
        navigate(action.path === '/necesidades' ? 'Lista diaria' : 'Compras')
        notify(action.success + ' · N.º ' + id)
        set(undefined)
      } else notify(await verify(actor, !!date))
      set(await panel(date))
    } catch (e) {
      if (action && e instanceof DuplicateReview) {
        ask({ ...action, body: { ...action.body, revision_duplicado: e.revision }, review: e.message })
      } else fail((e as Error).message)
    } finally {
      active.current = false
      working(false)
    }
  }
  useEffect(() => { void load() }, [actor])
  function save(path: string, body: object, success: string, review?: string) {
    if (review) ask({ path, body, success, review })
    else void load(data?.fecha, { path, body, success })
  }
  const pages: Page[] = manager ? ['Compras', 'Lista diaria', 'Registrar compra', 'Recepción'] : ['Compras', 'Registrar compra']
  return <div className="workspace purchases">
    <nav><small>Navegación</small>
      <button className="link" onClick={back}>{manager ? 'Carta' : 'Usuarios'}</button>
      {pages.map(p => <button key={p} disabled={busy} className={page === p ? '' : 'link'} onClick={() => navigate(p)}>{p}</button>)}
    </nav>
    <main>
      <div className="row heading"><h1>{page === 'Recepción' ? 'Recibir mercadería' : page} {order && '· ' + order.id}</h1>
        {(page === 'Compras' || page === 'Lista diaria') && data &&
          <label>Fecha<input type="date" disabled={busy} value={data.fecha}
            onChange={e => { if (e.target.value) void load(e.target.value) }} /></label>}
        <button className="link" disabled={busy || !online} onClick={() => load(data?.fecha)}>Actualizar</button>
      </div>
      {message && <p role="status">{message}</p>}
      {!online && <p role="alert">Sin conexión. Espera antes de guardar.</p>}
      {data && !data.productos.length && <p>No hay productos registrados para seleccionar.</p>}
      {data && <fieldset disabled={busy || !online || !data.productos.length}>
        {page === 'Compras' ? <Orders panel={data} manager={manager} save={save} complete={o => navigate('Registrar importes', [], o)} /> :
          page === 'Lista diaria' ? <Needs key={data.fecha} panel={data} save={save} useList={lines => navigate('Registrar compra', lines)} /> :
          page === 'Recepción' ? <Receipt panel={data} save={save} /> :
          <Document key={page} panel={data} order={order} initial={initial} manager={manager} save={save} back={() => navigate('Compras')} />}
      </fieldset>}
      {error && <p role="alert">{error}</p>}
      {pending && <dialog ref={dialog} onCancel={() => ask(undefined)} aria-labelledby="review">
        <h2 id="review">{pending.path === '' ? 'Posible compra duplicada' : pending.path === '/pagos' ? 'Confirmar desembolso' : 'Confirmar entrada'}</h2>
        <p>{pending.review}</p>
        <div className="row end"><button className="outline" onClick={() => ask(undefined)}>Volver</button>
          <button onClick={() => { ask(undefined); void load(data?.fecha, pending) }}>{pending.path === '' ? 'Registrar otra compra' : 'Confirmar'}</button></div>
      </dialog>}
    </main>
  </div>
}
