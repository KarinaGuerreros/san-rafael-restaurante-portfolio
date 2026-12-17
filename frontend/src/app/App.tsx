import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { api, ApiError, roles, type Identity, type Session } from '../api/access'
import { Logo } from '../components/Logo'
import { Cash, ManagerPanel } from '../features/cash/Cash'
import { Users } from '../features/Users'
import { Finance } from '../features/finance/Finance'
import { Inventory } from '../features/inventory/Inventory'
import { Purchases } from '../features/purchases/Purchases'
import { Kitchen, ServiceWithNotices } from '../features/kitchen/Kitchen'

export function App() {
  const [user, setUser] = useState<Identity | null>(null)
  const [online, setOnline] = useState<boolean>()
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [menu, setMenu] = useState(false)
  const [finance, setFinance] = useState<'Gastos' | 'Reportes'>()
  const [inventory, setInventory] = useState(false)
  const [purchases, setPurchases] = useState(false)
  const [until, setUntil] = useState(0)
  const active = useRef(false)
  const signingOut = useRef(localStorage.getItem('salidaPendiente') === '1')
  const sync = useCallback((session: Session) => {
    setOnline(true)
    if (signingOut.current) return
    setUser(session.usuario)
    setUntil(session.usuario ? Date.now() + session.segundos * 1000 : 0)
  }, [])

  const refresh = useCallback(async () => {
    try {
      if (signingOut.current) {
        await api('sesion')
        await api('sesion', 'DELETE')
        localStorage.removeItem('salidaPendiente')
        signingOut.current = false
      }
      const session = await api<Session>('sesion')
      if (user && !session.usuario) setMessage('Sesión finalizada. Vuelve a ingresar.')
      sync(session)
    } catch { setOnline(false) }
  }, [sync, user?.id])

  function logout() {
    localStorage.setItem('salidaPendiente', '1')
    signingOut.current = true
    active.current = false
    setUser(null)
    setUntil(0)
    setMenu(false)
    setPurchases(false)
    setInventory(false)
    setFinance(undefined)
    setOnline(undefined)
    setMessage('Vuelve a ingresar para acceder al panel.')
  }

  useEffect(() => {
    void refresh()
    const mark = () => { active.current = true }
    const focus = () => { if (!document.hidden) void refresh() }
    const timer = setInterval(async () => {
      if (user && active.current && !document.hidden && !signingOut.current) {
        active.current = false
        try { sync(await api<Session>('sesion/actividad', 'POST')); return } catch { /* comprobar sesión */ }
      }
      await refresh()
    }, 10000)
    document.addEventListener('pointerdown', mark)
    document.addEventListener('keydown', mark)
    document.addEventListener('visibilitychange', focus)
    return () => {
      clearInterval(timer)
      document.removeEventListener('pointerdown', mark)
      document.removeEventListener('keydown', mark)
      document.removeEventListener('visibilitychange', focus)
    }
  }, [refresh, sync])

  useEffect(() => {
    if (!until) return
    const timer = setTimeout(logout, Math.max(0, until - Date.now()))
    return () => clearTimeout(timer)
  }, [until])

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusy(true)
    setMessage('')
    try {
      const data = Object.fromEntries(new FormData(event.currentTarget))
      sync(await api<Session>('sesion', 'POST', data))
      active.current = false
    } catch (e) {
      const error = e as ApiError
      setMessage(error.message)
      if (!error.status || error.status === 419) await refresh()
    } finally { setBusy(false) }
  }

  const lan = <span role="status" className={'lan ' + (online ? 'ok' : '')}>
    {online === undefined ? 'Conectando…' : online ? 'LAN activa' : 'Sin conexión'}
  </span>

  if (!user) return <main className="login">
    <section className="brand"><div><Logo /></div>{lan}</section>
    <form onSubmit={login}>
      <strong>Acceso al restaurante</strong>
      <h1>Iniciar sesión</h1>
      <label>Usuario<input name="login" required maxLength={80} autoComplete="username" /></label>
      <label>Contraseña<input name="password" type="password" required autoComplete="current-password" /></label>
      {message && <p role="alert">{message}</p>}
      <button disabled={busy || !online}>{busy ? 'Ingresando…' : 'Ingresar'}</button>
      <p>Usa tu cuenta de trabajo.</p>
    </form>
  </main>

  const admin = user.cargo === 'ADMINISTRADOR'
  return <>
    <header>
      <Logo /><h1>{roles[user.cargo]}</h1>{lan}
      <button className="toggle" aria-expanded={menu} onClick={() => setMenu(!menu)}>Menú</button>
      <div className={menu ? 'profile open' : 'profile'}>
        <span>{user.nombre}</span>
        {(admin || user.cargo === 'GERENTE') && <button onClick={() => { setFinance(undefined); setInventory(false); setPurchases(!purchases); setMenu(false) }}>
          {purchases ? (admin ? 'Usuarios' : 'Carta') : 'Compras'}
        </button>}
        {user.cargo === 'GERENTE' && <button onClick={() => { setFinance(undefined); setPurchases(false); setInventory(!inventory); setMenu(false) }}>
          {inventory ? 'Carta' : 'Inventario'}
        </button>}
        {(admin || user.cargo === 'GERENTE') && <button onClick={() => {
          setInventory(false); setPurchases(false); setMenu(false)
          setFinance(finance ? undefined : 'Reportes')
        }}>{finance ? (admin ? 'Usuarios' : 'Carta') : 'Reportes'}</button>}
        {admin && !finance && <button onClick={() => {
          setPurchases(false); setMenu(false); setFinance('Gastos')
        }}>Gastos</button>}
        {user.cargo === 'COCINA' && <button onClick={logout}>Bloquear</button>}
        <button onClick={logout}>Salir</button>
      </div>
    </header>
    {finance && (admin || user.cargo === 'GERENTE')
      ? <Finance key={user.id} admin={admin} actor={user.id} initial={finance} online={!!online} />
      : inventory && user.cargo === 'GERENTE'
      ? <Inventory key={user.id} actor={user.id} online={!!online} />
      : purchases && (admin || user.cargo === 'GERENTE')
      ? <Purchases key={user.id} actor={user.id} manager={!admin} online={!!online} back={() => setPurchases(false)} />
      : admin
      ? <Users key={user.id} online={!!online} refresh={refresh} />
      : user.cargo === 'ATENCION'
      ? <ServiceWithNotices key={user.id} actor={user.id} online={!!online} refresh={refresh} />
      : user.cargo === 'GERENTE'
      ? <ManagerPanel key={user.id} actor={user.id} online={!!online} refresh={refresh} />
      : user.cargo === 'COCINA'
      ? <Kitchen key={user.id} online={!!online} refresh={refresh} />
      : <Cash key={user.id} actor={user.id} online={!!online} refresh={refresh} />}
  </>
}
