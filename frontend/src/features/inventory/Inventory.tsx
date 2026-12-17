import { useEffect, useRef, useState } from 'react'
import { categories, date, format, scaled, show, stock, storage, submit, units, verify, type Product, type Stock } from './api'
import { options, ProductForm, Withdrawal } from './Forms'
import './inventory.css'

const pages = ['Existencias', 'Vencimientos', 'Productos', 'Entrega a Cocina', 'Registrar baja'] as const
type Page = typeof pages[number] | 'Nuevo producto' | 'Editar producto'
type Navigate = (page: Page, product?: Product) => void
const normalize = (s: string) => s.normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()

function Expiries({ products, go }: { products: Product[]; go: Navigate }) {
  const groups = new Map<string, { p: Product; expiry: string; days: number; balance: bigint }>()
  for (const p of products) {
    for (const e of p.entradas) {
      if (!e.alerta || !e.vence_el || e.dias === null) continue
      const key = p.id + '/' + e.vence_el
      const row = groups.get(key) ?? { p, expiry: e.vence_el, days: e.dias, balance: 0n }
      row.balance += scaled(e.restante)
      groups.set(key, row)
    }
  }
  const rows = [...groups.values()].sort((a, b) => a.days - b.days)
  if (!rows.length) return <p>No hay próximos vencimientos.</p>
  return <table>
    <thead><tr><th>Producto</th><th>Remanente</th><th>Vencimiento</th><th>Estado</th><th>Acción</th></tr></thead>
    <tbody>{rows.map(({ p, expiry, days, balance }) => <tr key={p.id + expiry}>
      <td><b>{p.nombre}</b><p>{storage[p.clasificacion]}</p></td>
      <td data-label="Remanente">{format(balance)} {units[p.unidad]}</td>
      <td data-label="Vence">{date(expiry)}</td>
      <td data-label="Estado"><span className={days < 0 ? 'badge expired' : 'badge'}>
        {days < 0 ? 'Vencido · No disponible' : days === 0 ? 'Vence hoy' : days === 1 ? 'En 1 día' : 'En ' + days + ' días'}
      </span></td>
      <td><button className="link" onClick={() => go(days < 0 ? 'Registrar baja' : 'Entrega a Cocina', p)}>
        {days < 0 ? 'Registrar baja' : 'Entregar'}</button></td>
    </tr>)}</tbody>
  </table>
}

function Listing({ products, catalog, go }: { products: Product[]; catalog: boolean; go: Navigate }) {
  if (!products.length) return <p>Sin productos para mostrar.</p>
  return <table>
    <thead><tr><th>Producto</th><th>{catalog ? 'Unidad' : 'Disponible'}</th><th>Almacenamiento</th>
      {!catalog && <th>Próximo vencimiento</th>}<th>Acciones</th></tr></thead>
    <tbody>{products.map(p => {
      const next = p.entradas.find(e => !e.vencida)
      const expired = scaled(p.vencido) > 0n
      return <tr key={p.id}>
        <td><b>{p.nombre}</b>{catalog ? <p>{categories[p.categoria]}</p> :
          <p className={next?.alerta ? 'warning' : ''}>{!next ? 'No disponible' : next.alerta ? 'Próximo a vencer' : 'Disponible'}</p>}</td>
        <td data-label={catalog ? 'Unidad' : 'Disponible'}><b>{!catalog && show(p.disponible)} {units[p.unidad]}</b></td>
        <td data-label="Almacenamiento">{storage[p.clasificacion]}</td>
        {!catalog && <td data-label="Vence"><div>{next ? date(next.vence_el) : '—'}
          {expired && <p className="warning">Vencido · {show(p.vencido)} {units[p.unidad]}</p>}</div></td>}
        <td>{catalog ? <button className="link" onClick={() => go('Editar producto', p)}>Editar</button> :
          <>{next && <button className="link" onClick={() => go('Entrega a Cocina', p)}>Entregar</button>}
            {(next || expired) && <button className="link" onClick={() => go('Registrar baja', p)}>Baja</button>}</>}</td>
      </tr>
    })}</tbody>
  </table>
}

export function Inventory({ actor, online }: { actor: number; online: boolean }) {
  const [page, setPage] = useState<Page>('Existencias')
  const [data, setData] = useState<Stock>()
  const [selected, select] = useState<number>()
  const [search, find] = useState('')
  const [filter, classify] = useState('')
  const [busy, working] = useState(false)
  const [error, fail] = useState('')
  const [message, notify] = useState('')
  const active = useRef(false)
  const listing = page === 'Existencias' || page === 'Productos' || page === 'Vencimientos'
  const editing = page === 'Nuevo producto' || page === 'Editar producto'
  const go: Navigate = (next, p) => {
    select(p?.id)
    setPage(next)
    fail('')
    notify('')
    window.scrollTo(0, 0)
  }

  async function load(action?: { path: string; body: object; message: string }, review = false) {
    if (active.current) return
    active.current = true
    working(true)
    fail('')
    try {
      if (action) {
        await submit(actor, action.path, action.body)
        go(editing ? 'Productos' : 'Existencias')
        find('')
        classify('')
        setData(undefined)
        notify(action.message)
      } else notify(await verify(actor, review))
      setData(await stock())
    } catch (e) {
      fail((e as Error).message)
    } finally {
      working(false)
      active.current = false
    }
  }

  useEffect(() => { if (online) void load() }, [actor, online])
  useEffect(() => {
    if (!listing || !online) return
    let mounted = true
    const refresh = async () => {
      if (active.current || document.hidden) return
      try {
        const current = await stock()
        if (mounted && !active.current) setData(current)
      } catch { if (mounted) fail('No se pudo actualizar. Verifica la conexión.') }
    }
    const timer = setInterval(refresh, 30000)
    document.addEventListener('visibilitychange', refresh)
    return () => { mounted = false; clearInterval(timer); document.removeEventListener('visibilitychange', refresh) }
  }, [listing, online])

  const products = (data?.productos ?? []).filter(p => normalize(p.nombre).includes(normalize(search.trim()))
    && (!filter || p.clasificacion === filter))
  const product = data?.productos.find(p => p.id === selected)
  const save = (path: string, body: object, message: string) => void load({ path, body, message })
  const back = () => go(editing ? 'Productos' : 'Existencias')
  return <div className="workspace inventory">
    <nav><small>Inventario</small>{pages.map(p => <button key={p} disabled={busy}
      className={page === p || (editing && p === 'Productos') ? '' : 'link'} onClick={() => go(p)}>{p}</button>)}</nav>
    <main>
      <div className="heading">
        <h1>{page === 'Existencias' ? 'Inventario' : page === 'Vencimientos' ? 'Productos próximos a vencer' : page}</h1>
        <button className="link" disabled={!online || busy} onClick={() => load(undefined, true)}>Actualizar</button>
      </div>
      {message && <p role="status">{message}</p>}
      {!online && <p role="alert">Sin conexión. Se muestra la última consulta.</p>}
      {data && <fieldset disabled={busy || !online}>
        {listing ? <>
          <div className="filters">
            <label>Buscar producto<input type="search" name="buscar" placeholder="Nombre del producto" value={search}
              onChange={e => find(e.target.value)} /></label>
            <label>Almacenamiento<select value={filter} onChange={e => classify(e.target.value)}>
              <option value="">Todos</option>{options(storage)}</select></label>
            {(page === 'Productos' || !data.productos.length) && <button onClick={() => go('Nuevo producto')}>Nuevo producto</button>}
          </div>
          {page === 'Vencimientos' ? <Expiries products={products} go={go} /> :
            <Listing products={products} catalog={page === 'Productos'} go={go} />}
        </> : editing ? <ProductForm key={product?.revision ?? 'new'} product={product} save={save} back={back} /> :
          <Withdrawal key={page + (selected ?? '')} stock={data} selected={product} delivery={page === 'Entrega a Cocina'} save={save} back={back} />}
      </fieldset>}
      {error && <p role="alert">{error}</p>}
    </main>
  </div>
}
