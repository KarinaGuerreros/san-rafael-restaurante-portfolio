import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { ApiError } from '../api/access'
import { decimal, menuApi, soles, type Item, type Kind, type MenuData } from '../api/menu'
import './menu.css'

type Props = { manager: boolean; online: boolean; refresh: () => Promise<void> }
type Editing = { type: Kind; item?: Item }
const code = () => crypto.randomUUID().replaceAll('-', '')
const normalize = (text: string) => text.trim().normalize('NFD').replace(/\p{M}/gu, '').toLowerCase()
const label = (type: Kind, available: boolean) => type === 'PLATO'
  ? available ? 'Disponible' : 'Agotado'
  : available ? 'Activo' : 'Inactivo'

export function Menu({ manager, online, refresh }: Props) {
  const [data, setData] = useState<MenuData>()
  const [type, setType] = useState<Kind>('PLATO')
  const [search, setSearch] = useState('')
  const [category, setCategory] = useState('')
  const [editing, setEditing] = useState<Editing>()
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [error, setError] = useState('')
  const [retry, setRetry] = useState<{ item: Item; key: string }>()
  const dish = type === 'PLATO'

  const load = useCallback(async () => {
    try {
      setData(await menuApi.list())
      setError('')
    } catch (e) {
      setError('No se pudo actualizar la carta.')
      if ([401, 403, 419].includes((e as ApiError).status)) await refresh()
    }
  }, [refresh])

  useEffect(() => {
    if (!online) return
    void load()
    const update = () => { if (!document.hidden) void load() }
    document.addEventListener('visibilitychange', update)
    const timer = setInterval(update, 15000)
    return () => { clearInterval(timer); document.removeEventListener('visibilitychange', update) }
  }, [online, load])

  function tab(next: Kind) {
    setType(next)
    setCategory('')
    setSearch('')
    setNotice('')
  }

  async function toggle(item: Item, key = code()) {
    setBusy(true)
    setNotice('')
    try {
      await menuApi.toggle(item, key)
      setRetry(undefined)
      setNotice(item.nombre + ' · ' + label(item.tipo, !item.disponible))
      await load()
    } catch (e) {
      const failure = e as ApiError
      if (!failure.status || failure.status >= 500) setRetry({ item, key })
      else {
        setRetry(undefined)
        setNotice(failure.message)
        await load()
      }
    } finally { setBusy(false) }
  }

  const items = data?.articulos.filter(item => item.tipo === type &&
    (!category || item.categoria === category) && normalize(item.nombre).includes(normalize(search)))
  const disabled = busy || !online || !!retry || !data
  return <div className={manager ? 'workspace carta' : 'carta consulta'}>
    {manager && <nav aria-label="Navegación">
      <small>Navegación</small>
      <button aria-current="page" onClick={() => { tab('PLATO'); void load() }}>Carta <span>›</span></button>
    </nav>}
    <main>
      <div className="title">
        <div><small>Panel de {manager ? 'Gerente' : 'Atención'}</small><h2>Carta</h2></div>
        {manager && <button disabled={disabled} onClick={() => setEditing({ type })}>
          Registrar {dish ? 'plato' : 'adicional'}
        </button>}
      </div>
      <div className="switcher" role="group" aria-label="Tipo de artículo">
        <button aria-pressed={dish} onClick={() => tab('PLATO')}>Platos</button>
        <button aria-pressed={!dish} onClick={() => tab('ADICIONAL')}>Adicionales</button>
      </div>
      <div className="filters">
        {dish && <label>Categoría<select name="filtro" value={category} onChange={e => setCategory(e.target.value)}>
          <option value="">Todas las categorías</option>
          {data?.categorias.map(c => <option key={c}>{c}</option>)}
        </select></label>}
        <label>Buscar por nombre<input type="search" name="buscar" value={search}
          placeholder={dish ? 'Nombre del plato' : 'Nombre del adicional'} onChange={e => setSearch(e.target.value)} /></label>
      </div>
      {notice && <p role="status">{notice}</p>}
      {!online ? <p role="alert">Sin conexión. Los precios y la disponibilidad pueden haber cambiado.</p>
        : error && <p role="alert">{error} <button className="link" onClick={load}>Reintentar</button></p>}
      {retry && <p role="alert">Cambio por verificar · {retry.item.nombre}
        <button disabled={!online || busy} onClick={() => toggle(retry.item, retry.key)}>Verificar cambio</button></p>}
      {!items ? <p>Cargando carta…</p> : !items.length
        ? <p className="empty">{search || category ? 'No hay coincidencias. Revisa los filtros.'
          : dish ? 'Aún no hay platos registrados.' : 'Aún no hay adicionales registrados.'}</p>
        : <table>
          <thead><tr><th>Artículo</th><th>Tipo</th><th>Precio</th><th>Disponibilidad</th>
            {manager && <th aria-label="Acciones" />}</tr></thead>
          <tbody>{items.map(item => <tr key={item.id}>
            <td><div className="article">
              {item.foto && <img src={item.foto} alt={item.nombre} loading="lazy" />}
              <div>
                <b>{item.nombre}</b>
                {item.categoria && <span>{item.categoria}</span>}
                {item.descripcion && <span className="description">{item.descripcion}</span>}
              </div>
            </div></td>
            <td data-label="Tipo">{dish ? 'Plato' : 'Adicional'}</td>
            <td data-label="Precio">{soles(item.precio)}</td>
            <td data-label="Disponibilidad">
              {manager ? <button className={'state ' + (item.disponible ? 'on' : 'off')} disabled={disabled}
                aria-label={(item.disponible ? dish ? 'Marcar agotado' : 'Desactivar' : dish ? 'Marcar disponible' : 'Activar') + ': ' + item.nombre}
                onClick={() => toggle(item)}>
                {label(type, item.disponible)}<span aria-hidden="true"> ⇄</span>
              </button> : <span className={'badge ' + (item.disponible ? 'on' : 'off')}>{label(type, item.disponible)}</span>}
            </td>
            {manager && <td><button className="link" disabled={disabled} aria-label={'Editar ' + item.nombre}
              onClick={() => setEditing({ type, item })}>Editar</button></td>}
          </tr>)}</tbody>
        </table>}
      {editing && data && <Editor {...editing} categories={data.categorias} online={online}
        close={() => { setEditing(undefined); void load() }}
        saved={() => {
          setEditing(undefined)
          tab(editing.type)
          setNotice('Artículo guardado.')
          void load()
        }} refresh={refresh} />}
    </main>
  </div>
}

type EditorProps = Editing & Pick<Props, 'online' | 'refresh'> & {
  categories: string[]; close: () => void; saved: () => void
}

function Editor({ type, item, categories, online, close, saved, refresh }: EditorProps) {
  const dialog = useRef<HTMLDialogElement>(null)
  const key = useRef(code())
  const [file, setFile] = useState<File>()
  const [preview, setPreview] = useState<string>()
  const [remove, setRemove] = useState(false)
  const [price, setPrice] = useState(item?.precio.replace('.', ',') ?? '')
  const [error, setError] = useState<ApiError>()
  const [busy, setBusy] = useState(false)
  const [uncertain, setUncertain] = useState(false)
  const [confirm, setConfirm] = useState(false)
  const dish = type === 'PLATO'
  const photo = preview || (!remove && item?.foto)
  const validPrice = /^(0|[1-9]\d{0,11})([.,]\d{1,2})?$/.test(price)
  const frozen = busy || uncertain || confirm
  useEffect(() => { dialog.current?.showModal() }, [])
  useEffect(() => {
    const src = file && URL.createObjectURL(file)
    setPreview(src)
    return () => { if (src) URL.revokeObjectURL(src) }
  }, [file])

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!validPrice) return setError(new ApiError('Escribe el precio con hasta dos decimales.'))
    if (item && decimal(price) !== item.precio && !confirm && !uncertain) {
      setConfirm(true)
      return
    }
    const data = new FormData(event.currentTarget)
    data.set('tipo', type)
    data.set('precio', decimal(price))
    if (item) data.set('revision', item.revision)
    if (file) data.set('foto', file)
    else if (remove) data.set('retirar_foto', '1')
    setBusy(true)
    setError(undefined)
    try {
      await menuApi.save(data, key.current, item?.id)
      saved()
    } catch (e) {
      const failure = e as ApiError
      setUncertain(!failure.status || failure.status >= 500)
      setConfirm(false)
      setError(failure)
      if ([401, 403, 419].includes(failure.status)) await refresh()
    } finally { setBusy(false) }
  }

  return <dialog ref={dialog} aria-labelledby="article-title"
    onCancel={e => { e.preventDefault(); if (!busy && !uncertain) close() }}>
    <form onSubmit={save}>
      <small>Carta · {dish ? 'Platos' : 'Adicionales'}</small>
      <h2 id="article-title">{item ? 'Editar' : 'Registrar'} {dish ? 'plato' : 'adicional'}</h2>
      <fieldset inert={frozen}>
        <label>Nombre<input name="nombre" defaultValue={item?.nombre} maxLength={120} required /></label>
        <label>Descripción (opcional)
          <textarea name="descripcion" rows={2} maxLength={255} defaultValue={item?.descripcion ?? ''}
            placeholder="Hasta 255 caracteres" />
        </label>
        {dish && <label>Categoría<select name="categoria" required defaultValue={item?.categoria ?? ''}>
          <option disabled value="">Selecciona una categoría</option>
          {categories.map(c => <option key={c}>{c}</option>)}
        </select></label>}
        <div className="values">
          <label>Precio en soles<input name="precio" inputMode="decimal" value={price} required
            placeholder="0,00" onChange={e => setPrice(e.target.value)} />
            {validPrice && <span>{soles(price)}</span>}
          </label>
          <label>Disponibilidad<select name="disponible" defaultValue={item?.disponible === false ? '0' : '1'}>
            <option value="1">{label(type, true)}</option><option value="0">{label(type, false)}</option>
          </select></label>
        </div>
        {dish && <div className="photo">
          {photo && <img alt="Vista previa" src={photo} />}
          <div><label>{photo ? 'Reemplazar fotografía' : 'Fotografía opcional'}
            <span className="pick">{file?.name || 'Elegir archivo'}</span>
            <input type="file" accept="image/jpeg,image/png,image/webp" onChange={e => {
              const selected = e.target.files?.[0]
              e.target.value = ''
              if (!selected) return
              if (selected.size > 900 * 1024 || !['image/jpeg', 'image/png', 'image/webp'].includes(selected.type)) {
                setError(new ApiError('Usa JPG, PNG o WebP de hasta 900 KiB.'))
                return
              }
              setError(undefined)
              setFile(selected)
              setRemove(false)
            }} />
            JPG, PNG o WebP · Máximo 900 KiB
          </label>
          {photo && <button type="button" className="link" onClick={() => { setFile(undefined); setRemove(true) }}>Retirar fotografía</button>}</div>
        </div>}
      </fieldset>
      {confirm && <p className="price-confirm">El precio cambiará de {soles(item!.precio)} a {soles(price)} al guardar.</p>}
      {error && <p role="alert">{uncertain ? 'Resultado por verificar. Reintenta con la misma solicitud.'
        : Object.values(error.errors).flat().join(' ') || error.message}</p>}
      {!online && <p role="alert">Sin conexión al servidor local.</p>}
      <footer>
        <button type="button" className="link" disabled={busy || uncertain} onClick={confirm ? () => setConfirm(false) : close}>
          {confirm ? 'Volver' : 'Cancelar'}
        </button>
        <button disabled={busy || !online}>{busy ? 'Guardando…' : uncertain ? 'Verificar solicitud'
          : confirm ? 'Confirmar precio' : item ? 'Guardar cambios' : 'Registrar'}</button>
      </footer>
    </form>
  </dialog>
}
