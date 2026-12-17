import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { ApiError } from '../api/access'
import { menuApi, soles, type Item, type MenuData } from '../api/menu'
import { acknowledge, newKey, pending, room, write, type Account, type Delivery, type Intent, type Line, type Order, type Room, type Table } from '../api/attention'
import { Menu } from './Menu'
import './attention.css'

const number = (id: number, length = 2) => String(id).padStart(length, '0')
const cents = (line: Line) => BigInt(line.precio_unitario.replace('.', '')) * BigInt(line.cantidad)
function money(value: bigint) {
  return soles(String(value / 100n) + '.' + number(Number(value % 100n)))
}
const total = (lines: Line[]) => lines.reduce((sum, line) => sum + cents(line), 0n)
const title = (account: Account, tables: Table[]) => account.mesa_id
  ? 'Mesa ' + number(tables.find(t => t.id === account.mesa_id)!.numero)
  : account.modalidad === 'DELIVERY' ? 'Delivery' : 'Recojo'

function Timer({ start, offset }: { start: string; offset: number }) {
  const [now, setNow] = useState(Date.now)
  useEffect(() => {
    const interval = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(interval)
  }, [])
  const seconds = Math.max(0, Math.floor((now + offset) / 1000 - Number(start)))
  return <span className="elapsed">{[Math.floor(seconds / 3600), Math.floor(seconds / 60) % 60, seconds % 60]
    .map(value => number(value)).join(':')}</span>
}

function Confirm({ children, close }: { children: ReactNode; close: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null)
  useEffect(() => { dialog.current?.showModal() }, [])
  return <dialog ref={dialog} aria-labelledby="confirm-heading" onCancel={e => { e.preventDefault(); close() }}>
    {children}
  </dialog>
}

function Summary({ order }: { order: Order }) {
  return <>
    {order.lineas.map(line => <div className="pair" key={line.articulo_id}>
      <span>{line.cantidad} × {line.nombre} · {soles(line.precio_unitario)}</span>
      <b>{money(cents(line))}</b>
    </div>)}
    {order.observacion && <p>{order.observacion}</p>}
    <div className="pair sum">Total del pedido <b>{money(total(order.lineas))}</b></div>
  </>
}

type Basket = { items: Record<number, number>; note: string; order?: Order; delivery?: Delivery }
type Props = { actor: number; online: boolean; refresh: () => Promise<void> }
type Page = 'room' | 'account' | 'editor' | 'delivery' | 'menu'

export function Attention({ actor, online, refresh }: Props) {
  const [data, setData] = useState<Room>()
  const [offset, setOffset] = useState(0)
  const [page, setPage] = useState<Page>('room')
  const [filter, setFilter] = useState(0)
  const [opening, setOpening] = useState<Table>()
  const [selected, setSelected] = useState<number>()
  const [basket, setBasket] = useState<Basket>({ items: {}, note: '' })
  const [review, setReview] = useState<Order>()
  const [catalog, setCatalog] = useState<MenuData>()
  const [category, setCategory] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [uncertain, setUncertain] = useState<string>()
  const inFlight = useRef(false)
  const retry = useRef<{ intent: Intent; key: string } | null>(null)
  const account = data?.cuentas.find(a => a.id === selected)
  const disabled = busy || !online || !!uncertain

  function go(target: Page, id?: number) {
    setPage(target)
    setSelected(id)
    setOpening(undefined)
    setReview(undefined)
    setError('')
    setNotice('')
    window.scrollTo(0, 0)
  }

  const load = useCallback(async () => {
    const result = await room()
    setOffset(result.ahora * 1000 - Date.now())
    setData(result)
    return result
  }, [])

  useEffect(() => {
    if (!online) return
    let stopped = false
    async function update() {
      if (document.hidden || inFlight.current) return
      try {
        const ref = await pending(actor)
        if (stopped || inFlight.current) return
        if (ref) setUncertain(ref.key)
        const next = await load()
        if (stopped || inFlight.current) return
        if (!ref && uncertain) {
          retry.current = null
          setUncertain(undefined)
          go('room')
          setNotice('Revisa tus cuentas actualizadas antes de continuar.')
        } else if (selected && !next.cuentas.some(a => a.id === selected)) {
          go('room')
          setNotice('La atención terminó.')
        } else if (page === 'editor' && !review) setCatalog(await menuApi.list())
      } catch (e) {
        setError('No se pudo actualizar el salón. Comprueba la conexión.')
        if ([401, 403, 419].includes((e as ApiError).status)) void refresh()
      }
    }
    void update()
    const timer = setInterval(update, 15000)
    document.addEventListener('visibilitychange', update)
    return () => { stopped = true; clearInterval(timer); document.removeEventListener('visibilitychange', update) }
  }, [actor, online, page, selected, review, load, refresh, uncertain])

  function edit(order?: Order, delivery?: Delivery) {
    setBasket({ items: Object.fromEntries(order?.lineas.map(l => [l.articulo_id, l.cantidad]) ?? []),
      note: order?.observacion ?? '', order, delivery })
    setCategory('')
    setCatalog(undefined)
    go('editor', selected)
  }

  async function submit(intent: Intent, key?: string) {
    if (inFlight.current || !online) return
    inFlight.current = true
    setBusy(true)
    setError('')
    retry.current = { intent, key: key ?? newKey() }
    try {
      const id = await write(actor, intent, retry.current.key, !!key)
      retry.current = null
      setUncertain(undefined)
      const next = await load()
      if (intent.path.endsWith('/abrir')) {
        go('account', id)
        return
      }
      const parent = next.cuentas.find(a => a.pedidos.some(p => p.id === id))
      const order = parent?.pedidos.find(p => p.id === id)
      if (!parent || !order) { go('room'); return }
      if (order.estado_cocina) {
        go('account', parent.id)
        setNotice('Pedido ' + number(id, 3) + ' enviado a Cocina.')
      } else {
        setSelected(parent.id)
        setBasket(prev => ({ ...prev, order }))
        setReview(order)
      }
    } catch (e) {
      const failure = e as ApiError
      setOpening(undefined)
      setReview(undefined)
      setError(failure instanceof ApiError ? failure.message : 'No se pudo verificar la operación.')
      if ([401, 403, 419].includes(failure.status)) void refresh()
      try {
        const ref = await pending(actor)
        setUncertain(ref?.key)
        const next = await load()
        if (!ref && (!retry.current || !failure.status || failure.status >= 500)) {
          go('room')
          setNotice('Comprueba tus cuentas antes de continuar.')
        } else if (failure.status === 409 && page === 'editor') {
          const current = next.cuentas.find(a => a.id === selected)
          if (basket.order && !current?.pedidos.some(p => p.id === basket.order!.id && p.version === basket.order!.version)) {
            go(current ? 'account' : 'room', current?.id)
            setError(failure.message)
          } else setCatalog(await menuApi.list())
        }
      } catch { setUncertain('pendiente') }
    } finally {
      setBusy(false)
      inFlight.current = false
    }
  }

  const back = <button className="link" disabled={busy} onClick={() => go('room')}>‹ Salón</button>
  if (page === 'menu') return <><div className="return-room">{back}</div>
    <Menu manager={false} online={online} refresh={refresh} /></>

  const tables = data?.mesas ?? []
  const groups = [tables, tables.filter(t => t.cuenta_id), tables.filter(t => t.estado === 'DISPONIBLE')]
  const heading = account && <div className="pair">
    <h2>{title(account, tables)}</h2><Timer start={account.inicio} offset={offset} />
  </div>
  const chosen = (catalog?.articulos ?? []).filter(item => basket.items[item.id])
  const lines = chosen.map(item => ({ articulo_id: item.id, nombre: item.nombre,
    cantidad: basket.items[item.id], precio_unitario: item.precio }))
  function adjust(item: Item, delta: number) {
    setBasket(prev => ({ ...prev, items: { ...prev.items, [item.id]: Math.max(0, (prev.items[item.id] ?? 0) + delta) } }))
  }
  function card(item: Item) {
    return <button className="food" key={item.id} disabled={disabled || !item.disponible}
      aria-label={'Añadir ' + item.nombre} onClick={() => adjust(item, 1)}>
      {item.foto && <img src={item.foto} alt="" />}
      <span>{item.nombre}<span>{soles(item.precio)}</span></span>
      <b>{item.disponible ? '+' : 'Agotado'}</b>
    </button>
  }
  function save() {
    const draft = basket.order
    const target = draft ? { version: draft.version } : selected ? { cuenta_id: selected }
      : { modalidad: basket.delivery ? 'DELIVERY' : 'RECOJO', ...basket.delivery }
    void submit({ path: draft ? 'pedidos/' + draft.id : 'pedidos', method: draft ? 'PUT' : 'POST',
      body: { ...target, observacion: basket.note, lineas: chosen.map(item => ({
        articulo_id: item.id, cantidad: basket.items[item.id], revision: item.revision,
      })) } })
  }
  return <main className="attention">
    {!online && <p role="alert">Sin conexión al servidor local. Espera para continuar.</p>}
    {error && <p role="alert">{error}</p>}
    {notice && <p className="success" role="status">{notice}</p>}
    {uncertain && <div role="alert">Resultado pendiente. Revisa las cuentas antes de continuar.
      <button disabled={!online || busy} onClick={async () => {
        try {
          const ref = await pending(actor)
          if (ref && retry.current?.key === ref.key) await submit(retry.current.intent, ref.key)
          else {
            await load()
            if (!ref) { setUncertain(undefined); go('room') }
            else if (Date.now() - ref.created < 30000) {
              setError('La operación podría seguir en curso. Espera 30 segundos y vuelve a verificar.')
            } else if (window.confirm('No hay confirmación del servidor. ¿Revisaste tus cuentas y pedidos? Se retirará el aviso sin repetir la operación.')) {
              await acknowledge(actor, ref.key)
              setUncertain(undefined)
              go('room')
            }
          }
        } catch { setError('No se pudo verificar la operación.') }
      }}>Verificar operación</button>
    </div>}
    {!data && !error && <p role="status">Consultando mesas…</p>}
    {page === 'room' && data && <>
      <div className="room-head">
        <div><span className="eyebrow">Panel de Atención</span><h2>Salón</h2></div>
        <button onClick={() => go('menu')}>Carta</button>
        <button disabled={disabled} onClick={() => edit()}>Recojo</button>
        <button disabled={disabled} onClick={() => go('delivery')}>Delivery</button>
      </div>
      <div className="tabs">
        {['Todas', 'Mis mesas', 'Libres'].map((name, i) => <button key={name} aria-pressed={filter === i}
          onClick={() => setFilter(i)}>{name} · {groups[i].length}</button>)}
      </div>
      <div className="floor">
        {groups[filter].map(t => <button key={t.id} data-table={t.numero}
          className={t.cuenta_id ? 'mine' : t.mozo ? 'taken' : 'free'}
          disabled={busy || (!t.cuenta_id && (!!t.mozo || disabled))}
          onClick={() => t.cuenta_id ? go('account', t.cuenta_id) : setOpening(t)}>
          <b>{number(t.numero)}</b>
          <strong>{t.cuenta_id ? 'Mi mesa' : t.mozo ? 'Ocupada' : 'Libre'}</strong>
          {t.inicio ? <><span>{t.mozo}</span><Timer start={t.inicio} offset={offset} /></> : <span>Abrir mesa</span>}
        </button>)}
      </div>
      {!groups[filter].length && <p>{tables.length ? 'Sin mesas para esta vista.' : 'Plano pendiente de inicialización.'}</p>}
      {data.cuentas.some(a => !a.mesa_id) && <section><h3>Mis cuentas sin mesa</h3>
        <div className="cards">{data.cuentas.filter(a => !a.mesa_id).map(a =>
          <button key={a.id} className="food" onClick={() => go('account', a.id)}>
            {title(a, tables)} · Cuenta {number(a.id, 3)}<span>{a.nombre_entrega}</span>
          </button>)}</div></section>}
      {opening && <Confirm close={() => !busy && setOpening(undefined)}>
        <h2 id="confirm-heading">¿Abrir mesa {number(opening.numero)}?</h2>
        <p>Se te asignará esta mesa y se abrirá una cuenta general.</p>
        <footer><button className="link" disabled={busy} onClick={() => setOpening(undefined)}>Volver</button>
          <button disabled={disabled} onClick={() => void submit({ path: 'mesas/' + opening.id + '/abrir',
            method: 'POST', body: {} })}>Abrir mesa</button></footer>
      </Confirm>}
    </>}
    {page === 'delivery' && <>{back}<h2>Nuevo delivery</h2>
      <form className="sheet delivery" onSubmit={e => {
        e.preventDefault()
        const values = Object.fromEntries(new FormData(e.currentTarget)) as Delivery
        if (Object.values(values).some(v => !v.trim())) { setError('Completa los datos de entrega.'); return }
        edit(undefined, values)
      }}>
        <label>Nombre<input required name="nombre_entrega" maxLength={120} /></label>
        <label>Teléfono<input required type="tel" name="telefono" maxLength={32} /></label>
        <label>Dirección<input required name="direccion" maxLength={255} /></label>
        <div className="pair">Sin mesa ni recargo.<button disabled={disabled}>Continuar al pedido</button></div>
      </form></>}
    {page === 'account' && account && <>{back}{heading}
      <div className="pair"><h3>Cuenta general {number(account.id, 3)}</h3>
        <button disabled={disabled} onClick={() => edit()}>Nuevo pedido</button></div>
      {account.nombre_entrega && <p>{account.nombre_entrega} · {account.telefono} · {account.direccion}</p>}
      {!account.pedidos.length && <p>Aún no hay pedidos.</p>}
      {account.pedidos.map(order => <section key={order.id} className="sheet">
        <div className="pair"><h3>Pedido {number(order.id, 3)}</h3>
          <strong>{order.estado_cocina === 'EN_PREPARACION' ? 'En preparación' : order.estado_cocina ?? 'Borrador'}</strong></div>
        {order.enviado_en && <span>Enviado el {new Date(order.enviado_en.replace(' ', 'T') + 'Z')
          .toLocaleString('es-PE', { timeZone: 'America/Lima' })}</span>}
        <Summary order={order} />
        {!order.estado_cocina && <button disabled={disabled} onClick={() => edit(order)}>Editar borrador</button>}
      </section>)}
      <div className="pair sum">Total de la cuenta <b>{money(account.pedidos.reduce((sum, order) =>
        order.estado_cocina && order.estado_cocina !== 'CANCELADO' ? sum + total(order.lineas) : sum, 0n))}</b></div>
    </>}
    {page === 'editor' && <div className="compose-order">
      <section>{back}
        {heading ?? <h2>{basket.delivery ? 'Delivery · ' + basket.delivery.nombre_entrega : 'Recojo'}</h2>}
        {!catalog ? <p>Consultando carta…</p> : <>
          <div className="tabs">{catalog.categorias.map(c =>
            <button key={c} aria-pressed={c === (category || catalog.categorias[0])} onClick={() => setCategory(c)}>{c}</button>)}</div>
          <div className="cards">{catalog.articulos.filter(i => i.categoria === (category || catalog.categorias[0])).map(card)}</div>
          {!catalog.articulos.some(i => i.categoria === (category || catalog.categorias[0])) && <p>Sin platos en esta categoría.</p>}
          <h3>Adicionales</h3>
          <div className="cards">{catalog.articulos.filter(i => i.tipo === 'ADICIONAL').map(card)}</div>
        </>}
      </section>
      <section className="sheet basket">
        <div className="pair"><h3>Pedido {basket.order && number(basket.order.id, 3)}</h3><strong>Borrador</strong></div>
        {!chosen.length && <p>Elige un plato o adicional de la carta.</p>}
        {chosen.map(item => <div key={item.id} className="entry">
          <div className="pair">{item.nombre}<b>{soles(item.precio)}</b></div>
          <div className="quantity">
            <button disabled={disabled} aria-label={'Quitar ' + item.nombre} onClick={() => adjust(item, -1)}>−</button>
            {basket.items[item.id]}
            <button disabled={disabled || !item.disponible} aria-label={'Aumentar ' + item.nombre} onClick={() => adjust(item, 1)}>+</button>
            {!item.disponible && <strong>Agotado</strong>}
          </div>
        </div>)}
        <label>Observación<input name="observacion" maxLength={255} value={basket.note}
          onChange={e => setBasket({ ...basket, note: e.target.value })} /></label>
        <div className="pair sum">Total del pedido <b>{money(total(lines))}</b></div>
        <button disabled={disabled || !lines.length || chosen.some(i => !i.disponible)} onClick={save}>Revisar pedido</button>
      </section>
      {review && <Confirm close={() => !busy && setReview(undefined)}>
        <h2 id="confirm-heading">Pedido {number(review.id, 3)}</h2>
        <Summary order={review} />
        <p>Después del envío ya no podrás modificar este pedido.</p>
        <footer><button className="link" disabled={busy} onClick={() => setReview(undefined)}>Editar</button>
          <button disabled={disabled} onClick={() => void submit({ path: 'pedidos/' + review.id + '/enviar',
            method: 'POST', body: { version: review.version } })}>Enviar a Cocina</button></footer>
      </Confirm>}
    </div>}
  </main>
}
