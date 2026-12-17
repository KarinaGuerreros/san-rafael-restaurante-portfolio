import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { api, ApiError, roles, type Account } from '../api/access'

type Mode = 'crear' | 'editar' | 'estado' | 'clave'
type Props = { online: boolean; refresh: () => Promise<void> }

export function Users({ online, refresh }: Props) {
  const [users, setUsers] = useState<Account[]>()
  const [modal, setModal] = useState<{ mode: Mode; account?: Account }>()
  const [notice, setNotice] = useState('')
  const load = useCallback(async () => {
    try { setUsers((await api<{ usuarios: Account[] }>('usuarios')).usuarios) }
    catch (e) {
      setNotice((e as Error).message)
      await refresh()
    }
  }, [refresh])
  useEffect(() => { if (online) void load() }, [load, online])

  function manage(account?: Account) {
    setNotice('')
    setModal({ account, mode: account ? 'editar' : 'crear' })
  }
  return <div className="workspace">
    <nav aria-label="Navegación">
      <small>Navegación</small>
      <button aria-current="page" onClick={() => { setNotice(''); void load() }}>Configuración <span>›</span></button>
      <time>{new Date().toLocaleDateString('es-PE', { dateStyle: 'medium' })}</time>
    </nav>
    <main>
      <div className="title">
        <div><small>Configuración</small><h2>Usuarios</h2></div>
        <button onClick={() => manage()} disabled={!online}>+ Crear usuario</button>
      </div>
      {notice && <p role="status">{notice}</p>}
      {!users ? <p>Cargando usuarios…</p> :
        <table>
          <thead><tr><th>Nombre</th><th>Usuario</th><th>Cargo</th><th>Estado</th><th aria-label="Acciones" /></tr></thead>
          <tbody>{users.map(account => <tr key={account.id}>
            <td data-label="Nombre"><b>{account.nombre}</b></td>
            <td data-label="Usuario">{account.login}</td>
            <td data-label="Cargo">{roles[account.cargo]}</td>
            <td data-label="Estado"><span className={account.activo ? 'badge on' : 'badge'}>{account.activo ? 'Activo' : 'Inactivo'}</span></td>
            <td><button className="link" disabled={!online} aria-label={'Gestionar a ' + account.nombre} onClick={() => manage(account)}>Gestionar</button></td>
          </tr>)}</tbody>
        </table>}
      <p>Cocina utiliza una sola cuenta compartida para su pantalla.</p>
      {modal && <Editor key={modal.mode} {...modal} online={online} refresh={refresh}
        change={mode => setModal({ ...modal, mode })} close={() => setModal(undefined)}
        done={async () => {
          setModal(undefined)
          setNotice('Cambios guardados.')
          await refresh()
          await load()
        }} />}
    </main>
  </div>
}

type EditorProps = Props & {
  mode: Mode; account?: Account; change: (mode: Mode) => void; close: () => void; done: () => void
}

function Editor({ mode, account, change, close, done, online, refresh }: EditorProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<ApiError>()
  const [uncertain, setUncertain] = useState(false)
  const key = useRef(crypto.randomUUID().replaceAll('-', ''))
  useEffect(() => { dialog.current?.showModal() }, [])

  const action = account?.activo ? 'Desactivar' : 'Activar'
  const title = { crear: 'Crear usuario', editar: 'Gestionar usuario',
    estado: action + ' a ' + account?.nombre, clave: 'Restablecer acceso de ' + account?.nombre }[mode]
  const submit = { crear: 'Crear usuario', editar: 'Guardar cambios', estado: action, clave: 'Restablecer contraseña' }[mode]
  const field = (name: string) => error?.errors[name]?.map(text => <span className="error" key={text}>{text}</span>)

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    if (form.get('password') !== form.get('confirm')) {
      setError(new ApiError('Las contraseñas no coinciden.'))
      return
    }
    form.delete('confirm')
    const body = mode === 'estado' ? { activo: !account?.activo } : Object.fromEntries(form)
    const path = 'usuarios' + (account ? '/' + account.id : '') + (mode === 'estado' || mode === 'clave' ? '/' + mode : '')
    setBusy(true)
    setError(undefined)
    try {
      await api(path, mode === 'crear' ? 'POST' : mode === 'estado' ? 'PATCH' : 'PUT', body, key.current)
      done()
    } catch (e) {
      const failure = e as ApiError
      const unknown = !failure.status || failure.status >= 500
      setUncertain(unknown)
      setError(unknown ? new ApiError('Resultado por verificar. Reintenta con la misma solicitud al recuperar la conexión.') : failure)
      if ([401, 403, 419].includes(failure.status)) await refresh()
    } finally { setBusy(false) }
  }

  return <dialog ref={dialog} aria-labelledby="editor" onCancel={e => { e.preventDefault(); if (!busy) close() }}>
    <form onSubmit={save}>
      <small>Configuración · Usuarios</small>
      <h2 id="editor">{title}</h2>
      {mode === 'editar' && account && <p>ID {account.id} · {account.activo ? 'Activo' : 'Inactivo'} · Alta: {account.creado_en
        ? new Date(account.creado_en.replace(' ', 'T') + 'Z').toLocaleDateString('es-PE', { timeZone: 'America/Lima' }) : 'Sin fecha registrada'}</p>}
      <fieldset inert={busy || uncertain}>
        {(mode === 'editar' || mode === 'crear') && <>
          <label>Nombre<input name="nombre" required maxLength={120} defaultValue={account?.nombre} />{field('nombre')}</label>
          <label>Usuario<input name="login" required maxLength={80} defaultValue={account?.login} autoComplete="off" />{field('login')}</label>
          <label>Cargo<select name="cargo" required defaultValue={account?.cargo ?? ''}>
            <option value="" disabled>Seleccionar cargo</option>
            {Object.entries(roles).map(([code, text]) => <option key={code} value={code}>{text}</option>)}
          </select>{field('cargo')}</label>
        </>}
        {(mode === 'crear' || mode === 'clave') && <>
          {mode === 'clave' && <p>Se cerrarán las sesiones de esta cuenta.</p>}
          <label>Nueva contraseña<input name="password" type="password" required minLength={8} autoComplete="new-password" />
            Mínimo 8 caracteres. Máximo 72 bytes.{field('password')}</label>
          <label>Confirmar contraseña<input name="confirm" type="password" required autoComplete="new-password" /></label>
        </>}
        {mode === 'estado' && <p>{account?.activo ? 'Se cerrarán sus sesiones y se impedirá el ingreso.' : 'La cuenta podrá volver a iniciar sesión.'}</p>}
        {mode === 'editar' && <div className="options">
          <button type="button" className="link" onClick={() => change('clave')}>Restablecer contraseña</button>
          <button type="button" className="link" onClick={() => change('estado')}>{action} cuenta</button>
        </div>}
      </fieldset>
      {error && <p role="alert">{error.message}</p>}
      {!online && <p role="alert">Sin conexión al servidor local.</p>}
      <footer>
        <button type="button" className="link" disabled={busy} onClick={close}>Cancelar</button>
        <button disabled={busy || !online}>{busy ? 'Guardando…' : uncertain ? 'Verificar solicitud' : submit}</button>
      </footer>
    </form>
  </dialog>
}
