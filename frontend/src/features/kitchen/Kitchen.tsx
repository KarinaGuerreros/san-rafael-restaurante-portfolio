import { useEffect, useRef, useState, useCallback } from 'react'
import { Attention } from '../Attention'
import { ApiError } from '../../api/access'
import { useQueue } from './live'
import { resolveOrder, type State } from './actions'
import './kitchen.css'

type Location = { id: number; modalidad: 'MESA' | 'RECOJO' | 'DELIVERY'; mesa: number | null }
type Ticket = Location & {
  inicio: string; version: number; observacion: string | null
  lineas: { cantidad: number; nombre: string; tipo: 'PLATO' | 'ADICIONAL' }[]
}
type Queue = { ahora: number; pedidos: Ticket[] }
type Notice = Location & { estado_cocina: State; finalizado_en: string }
type Props = { online: boolean; refresh: () => Promise<void> }
const digits = (value: number, places = 2) => String(value).padStart(places, '0')
const destination = (ticket: Location) => ticket.mesa ? 'Mesa ' + digits(ticket.mesa)
  : ticket.modalidad === 'DELIVERY' ? 'Delivery' : 'Recojo'
const clock = new Intl.DateTimeFormat('es-PE', { timeZone: 'America/Lima', hour: '2-digit', minute: '2-digit', hourCycle: 'h23' })
function elapsed(seconds: number) {
  return digits(Math.floor(seconds / 60)) + ':' + digits(seconds % 60)
}

function Cancel({ order, close, confirm, disabled }: {
  order: Ticket; close: () => void; confirm: () => void; disabled: boolean
}) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { dialog.current?.showModal() }, [])
  return <dialog ref={dialog} onCancel={close} aria-labelledby="cancel-title">
    <small>{destination(order)}</small>
    <h2 id="cancel-title">¿Cancelar el pedido {digits(order.id, 3)}?</h2>
    <p>Saldrá de la cola de preparación.</p>
    <footer><button className="link" onClick={close}>Volver</button>
      <button disabled={disabled} onClick={confirm}>Cancelar pedido</button></footer>
  </dialog>
}

export function Kitchen({ online, refresh }: Props) {
  const { data, live, failed, reload } = useQueue<Queue>(online, null, refresh)
  const [cancel, setCancel] = useState<Ticket>()
  const [busy, setBusy] = useState(false)
  const [message, setMessage] = useState('')
  const [now, setNow] = useState(0)
  const writing = useRef(false)
  const disabled = !online || failed || busy
  const orders = data?.pedidos ?? []
  useEffect(() => {
    if (!data) return
    const base = performance.now()
    const tick = () => setNow(data.ahora + (performance.now() - base) / 1000)
    tick()
    const interval = setInterval(tick, 1000)
    return () => clearInterval(interval)
  }, [data])

  async function finish(order: Ticket, state: State) {
    if (disabled || writing.current) return
    writing.current = true
    setBusy(true)
    setCancel(undefined)
    setMessage('')
    try {
      await resolveOrder(order.id, order.version, state)
    } catch (e) {
      const error = e as ApiError
      setMessage(error.status === 409 ? error.message : 'Resultado sin confirmar. Revisa la cola actualizada.')
      if ([401, 403, 419].includes(error.status)) void refresh()
    } finally {
      reload()
      writing.current = false
      setBusy(false)
    }
  }

  return <main className="kitchen">
    <div className="k-top">
      <h2>En preparación</h2>
      {data && <b>{orders.length} {orders.length === 1 ? 'pedido' : 'pedidos'}</b>}
      <span>Más antiguo primero</span>
      <span>Turno sin definir {now > 0 && '· ' + clock.format(now * 1000)}</span>
    </div>
    {(!online || failed) ? <p role="alert">Sin respuesta del servidor local. Los datos pueden estar desactualizados.</p>
      : !live && <p className="k-warning" role="status">Reconectando avisos · Consulta de respaldo cada 3 s</p>}
    {message && <p role="alert">{message} <button className="link" onClick={() => setMessage('')}>Cerrar</button></p>}
    {!data && online && !failed && <p role="status">Consultando pedidos…</p>}
    {data && online && !failed && !orders.length && <section className="k-empty">
      <span aria-hidden="true">✓</span><h2>Sin pedidos en cola</h2>
      <p>Los pedidos aparecerán cuando Atención los envíe.</p>
    </section>}
    <div className="k-grid">
      {orders.map(order => <article key={order.id} data-order={order.id}>
        <div className="k-head">
          <div><h3>{destination(order)}</h3>N.º {digits(order.id, 3)} · {clock.format(Number(order.inicio) * 1000)}</div>
          <div><b>{elapsed(Math.max(0, Math.floor(now - Number(order.inicio))))}</b>min : seg</div>
        </div>
        <ul>{order.lineas.map((line, index) => <li key={index}>
          <b>{line.cantidad}</b> {line.nombre}{line.tipo === 'ADICIONAL' && <small>Adicional</small>}
        </li>)}</ul>
        {order.observacion && <div className="k-note"><small>Observación</small>{order.observacion}</div>}
        <div className="k-actions">
          <button disabled={disabled} onClick={() => setCancel(order)}>Cancelar</button>
          <button disabled={disabled} onClick={() => void finish(order, 'LISTO')}>Marcar listo</button>
        </div>
      </article>)}
    </div>
    {cancel && orders.some(o => o.id === cancel.id) && <Cancel order={cancel} disabled={disabled}
      close={() => setCancel(undefined)} confirm={() => void finish(cancel, 'CANCELADO')} />}
    <p className="k-hint">Pantalla de uso compartido. Bloquéala al ausentarte.</p>
  </main>
}

export function ServiceWithNotices({ actor, online, refresh }: Props & { actor: number }) {
  const { data, live } = useQueue<{ avisos: Notice[] }>(online, actor, refresh)
  const [hidden, setHidden] = useState<number[]>([])
  const latest = data?.avisos.at(-1)?.id
  // Actualizar la cuenta mediante la entrada existente sin desmontar un borrador en edición.
  const update = useCallback(() => refresh(), [refresh, latest])
  return <>
    {online && !live && <div className="k-warning" role="status">Reconectando avisos · Consulta de respaldo cada 3 s</div>}
    <div aria-live="polite">{data?.avisos.filter(n => !hidden.includes(n.id)).map(n =>
      <div className={'k-notice ' + n.estado_cocina} key={n.id} data-notice={n.id}>
        <b>{destination(n)} · Pedido {digits(n.id, 3)} {n.estado_cocina === 'LISTO' ? 'listo' : 'cancelado'}</b>
        <button className="link" onClick={() => setHidden(prev => [...prev, n.id])}>Cerrar</button>
      </div>)}</div>
    <Attention actor={actor} online={online} refresh={update} />
  </>
}
