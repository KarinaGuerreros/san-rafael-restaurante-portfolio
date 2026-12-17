import { useCallback, useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { ApiError } from '../../api/access'
import { decimal, soles } from '../../api/menu'
import { Logo } from '../../components/Logo'
import { Menu } from '../Menu'
import { methods, panel, payment, reference, submit, verify, type Bill, type Document, type Intent,
  type Medium, type Panel, type Payment, type Ref } from './api'
import './cash.css'

type Props = { actor: number; online: boolean; refresh: () => Promise<void> }
type Confirmation = Intent & { title: string; label: string; info: string; bill?: Bill }
type View = 'accounts' | 'operations' | 'expense' | 'void'
const digits = (id: number) => String(id).padStart(3, '0')
const place = (b: Bill) => b.mesa ? 'Mesa ' + String(b.mesa).padStart(2, '0') : b.modalidad === 'DELIVERY' ? 'Delivery' : 'Recojo'
const local = (value: string) => new Date(value.replace(' ', 'T') + 'Z').toLocaleString('es-PE', { timeZone: 'America/Lima' })
const fields = (e: FormEvent<HTMLFormElement>) => {
  e.preventDefault()
  return Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>
}
const amount = '(0|[1-9][0-9]{0,11})([.,][0-9]{1,2})?'

function Detail({ bill, print = false }: { bill: Bill; print?: boolean }) {
  return <section className="bill">
    <div className="cash-row"><h3>{place(bill)}</h3><strong>Cuenta {digits(bill.id)}</strong></div>
    <p>{local(bill.abierta_en)}{!print && ' · ' + bill.mozo}</p>
    {bill.borrador && !print && <p>Hay un borrador sin enviar.</p>}
    {bill.pedidos.map(order => {
      const cancelled = order.estado_cocina === 'CANCELADO'
      if (print && cancelled) return null
      return <div key={order.id} className={cancelled ? 'cancelled' : ''}>
        <div className="cash-row order-number"><b>Pedido {digits(order.id)}</b>
          <b>{cancelled ? 'Cancelado' : soles(order.subtotal)}</b></div>
        {order.lineas.map(line => <div key={line.id} className="cash-row line">
          <span>{line.cantidad} × {line.nombre} · {soles(line.precio_unitario)}</span>
          <span>{soles(line.importe)}</span>
        </div>)}
        {order.observacion && !print && <p>{order.observacion}</p>}
      </div>
    })}
    <div className="cash-row bill-total"><b>Total de la cuenta</b><b>{soles(bill.total)}</b></div>
  </section>
}

function Modal({ children, close }: { children: ReactNode; close: () => void }) {
  const ref = useRef<HTMLDialogElement>(null)
  useEffect(() => { ref.current?.showModal() }, [])
  return <dialog ref={ref} aria-labelledby="cash-modal" onCancel={e => { e.preventDefault(); close() }}>{children}</dialog>
}

function Voucher({ doc, save, back, disabled }: {
  doc: Document; save: (data: Record<string, string>) => void; back: () => void; disabled: boolean
}) {
  const [type, setType] = useState(doc.tipo || 'BOLETA')
  return <form className="paper cash-form" onSubmit={e => save({ tipo: type, ...fields(e) })}>
    <small>Cuenta {digits(doc.cuenta_id)}</small><h2>Comprobante externo</h2>
    <div className="cash-row">{['BOLETA', 'FACTURA'].map(t => <button type="button" key={t}
      aria-pressed={t === type} disabled={!!doc.tipo} onClick={() => setType(t)}>{t === 'BOLETA' ? 'Boleta' : 'Factura'}</button>)}</div>
    {type === 'FACTURA' && <>
      <label>RUC<input name="ruc" inputMode="numeric" pattern="[0-9]{11}" maxLength={11} required
        readOnly={!!doc.tipo} defaultValue={doc.ruc} /></label>
      <label>Razón social<input name="razon_social" required maxLength={255} readOnly={!!doc.tipo} defaultValue={doc.razon_social} /></label>
    </>}
    <label>Número externo<input name="numero" maxLength={64} readOnly={!!doc.numero} defaultValue={doc.numero ?? ''} /></label>
    <p>Completa el número cuando el sistema externo emita el comprobante.</p>
    <footer><button type="button" className="link" onClick={back}>Volver</button>
      {!doc.numero && <button disabled={disabled}>Guardar referencia</button>}</footer>
  </form>
}

export function ManagerPanel(props: Props) {
  const [cash, setCash] = useState(false)
  return <>
    <div className="manager-switch"><button aria-pressed={!cash} onClick={() => setCash(false)}>Carta</button>
      <button aria-pressed={cash} onClick={() => setCash(true)}>Gastos menores y anulaciones</button></div>
    {cash ? <Cash {...props} manager /> : <Menu manager online={props.online} refresh={props.refresh} />}
  </>
}

export function Cash({ actor, online, refresh, manager = false }: Props & { manager?: boolean }) {
  const [data, setData] = useState<Panel>()
  const [view, setView] = useState<View>(manager ? 'expense' : 'accounts')
  const [selected, setSelected] = useState<number>()
  const [choice, setChoice] = useState<{ revision: string; medium: Medium }>()
  const [confirm, setConfirm] = useState<Confirmation>()
  const [voucher, setVoucher] = useState<Document>()
  const [target, setTarget] = useState<{ cuenta: Bill; cobro?: Payment }>()
  const [busy, setBusy] = useState(false)
  const [stale, setStale] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [pending, setPending] = useState<Ref>()
  const saved = useRef<{ ref: Ref; intent: Intent } | null>(null)
  const writing = useRef(false)
  const disabled = !online || busy || !!pending || stale
  const shift = data?.turnos[0]
  const bill = data?.cuentas.find(c => c.id === selected) ?? data?.cuentas[0]
  const medium = choice && choice.revision === bill?.revision ? choice.medium : undefined

  const load = useCallback(async () => {
    try {
      const current = await panel()
      setData(current)
      setStale(false)
    } catch (e) {
      setStale(true)
      if ([401, 403, 419].includes((e as ApiError).status)) void refresh()
    }
  }, [refresh])

  const check = useCallback(async () => {
    const ref = await reference(actor)
    if (ref) {
      const result = await verify(actor, ref)
      if (!result) { setPending(ref); return }
      setNotice('Operación confirmada · Registro ' + digits(result.resultado_id))
      setVoucher(undefined)
      setTarget(undefined)
      saved.current = null
    }
    setPending(undefined)
  }, [actor])

  useEffect(() => {
    if (!online) return
    let reading = false
    async function sync() {
      if (document.hidden || reading || writing.current) return
      reading = true
      try { await check(); await load() } catch { setStale(true) } finally { reading = false }
    }
    void sync()
    const timer = setInterval(sync, 15000)
    document.addEventListener('visibilitychange', sync)
    return () => { clearInterval(timer); document.removeEventListener('visibilitychange', sync) }
  }, [online, check, load])

  function navigate(page: View) {
    setView(page); setTarget(undefined); setVoucher(undefined); setChoice(undefined)
    setError(''); setNotice('')
  }

  async function run(intent: Intent, retry?: Ref) {
    if (writing.current || !online) return
    writing.current = true
    setBusy(true); setError(''); setNotice(''); setConfirm(undefined)
    try {
      const ref = retry ?? { key: Array.from(crypto.getRandomValues(new Uint8Array(16)),
        n => n.toString(16).padStart(2, '0')).join(''), path: intent.path, created: Date.now(),
        id: intent.data.cuenta_id ?? intent.data.cobro_id ?? intent.data.turno_id }
      if (retry) {
        const existing = await reference(actor)
        if (existing?.key !== ref.key || await verify(actor, ref)) {
          await check()
          setNotice('Revisa las operaciones confirmadas del turno.')
          return
        }
      } else await reference(actor, ref)
      saved.current = { ref, intent }
      setPending(ref)
      const result = await submit(actor, intent, ref)
      saved.current = null
      setPending(undefined)
      navigate(manager ? view : intent.path === 'comprobantes' ? view : 'accounts')
      setNotice(intent.success + ' · Registro ' + digits(result.id))
    } catch (e) {
      const failure = e as ApiError
      if ([401, 403, 419].includes(failure.status)) void refresh()
      if (failure.status === 409) { setTarget(undefined); setVoucher(undefined); setChoice(undefined) }
      setError(failure instanceof ApiError ? failure.message : 'No se pudo guardar o verificar la clave de la operación.')
      try { await check() } catch { setStale(true) }
    } finally {
      await load()
      setBusy(false)
      writing.current = false
    }
  }

  async function reconcile() {
    try {
      await check()
      await load()
      if (!pending) return
      const current = await reference(actor)
      if (current?.key !== pending.key) return
      if (saved.current?.ref.key === pending.key) {
        if (window.confirm('¿Reintentar solo el registro local con la misma clave? No repitas el pago externo.')) {
          await run(saved.current.intent, pending)
        }
      } else if (Date.now() - pending.created > 30000 && window.confirm(
        'No hay confirmación. ¿Ya revisaste la cuenta y las operaciones del turno? Se retirará el aviso sin repetir el registro.')) {
        await reference(actor, pending.key)
        setPending(undefined)
      }
    } catch { setError('No se pudo verificar la operación. No repitas el pago.') }
  }

  const docFor = (id: number) => data?.comprobantes.find(d => d.cuenta_id === id)
  const openDoc = (id: number) => setVoucher(docFor(id) ?? { cuenta_id: id, tipo: '' })
  const findPayment = async (id: number) => {
    setError(''); setTarget(undefined)
    try {
      const info = await payment(id)
      if (info.cobro.anulado_en) setError('El cobro ya está anulado.')
      else setTarget(info)
    } catch (e) { setError((e as ApiError).message) }
  }

  function operations(current: Panel) {
    return <section className="paper operations">
      <h3>{manager ? 'Cobros de turnos abiertos' : 'Operaciones del turno'}</h3>
      {!current.cobros.length && <p>Sin cobros registrados.</p>}
      {current.cobros.map(p => <div className="cash-row" key={p.id}>
        <div><b>Cobro {digits(p.id)} · Cuenta {digits(p.cuenta_id)}</b>
          <p>{local(p.cobrado_en)} · {methods[p.medio]} · {p.anulado_en ? 'Anulado' : 'Confirmado'}</p></div>
        <b>{soles(p.importe)}</b>
        {!p.anulado_en && <button className="link" disabled={disabled}
          onClick={() => manager ? void findPayment(p.id) : openDoc(p.cuenta_id)}>
          {manager ? 'Revisar cobro' : 'Comprobante externo'}</button>}
      </div>)}
      {!manager && current.gastos.map(g => <div className="cash-row" key={g.id}>
        <span>Gasto menor · {g.fecha} · {g.concepto}</span><b>− {soles(g.importe)}</b>
      </div>)}
    </section>
  }

  return <main className="cash">
    <div className="cash-row heading">
      <div><span>Panel de {manager ? 'Gerente' : 'Cajero'}</span>
        <h2>{manager ? 'Caja' : shift ? view === 'operations' ? 'Operaciones del turno' : 'Cuentas por cobrar' : 'Caja'}</h2></div>
      {manager ? <div className="cash-row">
        <button aria-pressed={view === 'expense'} onClick={() => navigate('expense')}>Gasto menor</button>
        <button aria-pressed={view === 'void'} onClick={() => navigate('void')}>Anulaciones</button>
      </div> : shift && <span className="badge on">Caja abierta · Turno {shift.numero} · {shift.cajero}</span>}
    </div>
    {(!online || stale) && <p role="alert">Sin datos actualizados. Espera a recuperar la conexión.</p>}
    {error && <p role="alert">{error}</p>}
    {notice && <p role="status">{notice}</p>}
    {pending && !busy && <section role="alert"><b>Operación por verificar · {pending.path} {pending.id}</b>
      <p>La respuesta no llegó. No vuelvas a cobrar. Revisa las operaciones del turno.</p>
      <button disabled={!online || stale} onClick={reconcile}>Verificar resultado</button></section>}
    {!data && online && !stale && <p>Consultando caja…</p>}
    {data && !manager && !shift && <form className="paper cash-form" onSubmit={e => {
      const input = fields(e)
      void run({ path: 'turnos', data: { numero: Number(input.numero), dinero_inicial: decimal(input.dinero_inicial) },
        success: 'Turno abierto' })
    }}>
      <small>Caja · {data.fecha}</small><h2>Abrir turno</h2>
      <label>Turno<select name="numero"><option value="1">Turno 1</option><option value="2">Turno 2</option></select></label>
      <label>Dinero inicial en soles<input name="dinero_inicial" inputMode="decimal" required pattern={amount} placeholder="0,00" /></label>
      <button disabled={disabled}>Confirmar apertura</button>
    </form>}
    {data && !manager && shift && (voucher
      ? <Voucher doc={voucher} disabled={disabled} back={() => setVoucher(undefined)} save={values =>
        void run({ path: 'comprobantes', data: { ...values, cuenta_id: voucher.cuenta_id, turno_id: shift.id },
          success: 'Referencia guardada' })} />
      : view === 'operations' ? <>
        <button className="link" onClick={() => navigate('accounts')}>‹ Cuentas por cobrar</button>{operations(data)}
      </> : <div className="checkout">
        <div className="bill-list">
          {!bill && <p>No hay cuentas por cobrar.</p>}
          {data.cuentas.map(b => <button key={b.id} data-bill={b.id} aria-pressed={bill?.id === b.id}
            onClick={() => { setSelected(b.id); setChoice(undefined); setNotice(''); setError('') }}>
            <span>{place(b)}<span>Cuenta {digits(b.id)} · {b.mozo}</span></span><b>{soles(b.total)}</b></button>)}
          <button className="outline" onClick={() => navigate('operations')}>Operaciones del turno</button>
          <button className="outline" disabled={disabled} onClick={() => setConfirm({
            path: 'turnos/cerrar', data: { turno_id: shift.id }, title: '¿Cerrar el turno ' + shift.numero + '?',
            label: 'Cerrar turno', info: 'Apertura ' + local(shift.abierto_en) + '. Ya no podrás registrar operaciones en este turno.',
            success: 'Turno cerrado',
          })}>Cerrar turno</button>
        </div>
        {bill && <>
          <div className="paper consumption"><Detail bill={bill} />
            <button className="outline" disabled={disabled} onClick={async () => {
              try {
                const fresh = await panel()
                setData(fresh)
                if (!fresh.cuentas.some(b => b.revision === bill.revision)) {
                  setError('La cuenta cambió. Revísala antes de imprimir.'); return
                }
                await document.querySelector<HTMLImageElement>('.receipt img')?.decode()
                window.print()
              } catch { setError('No se pudo imprimir la cuenta.') }
            }}>Imprimir cuenta</button>
          </div>
          <section className="paper pay">
            <h3>Medio de pago</h3><p>Selecciona un solo medio.</p>
            <div className="methods">{(Object.keys(methods) as Medium[]).map(m =>
              <label key={m}><input type="radio" name="medio" value={m} checked={medium === m}
                onChange={() => setChoice({ medium: m, revision: bill.revision })} />{methods[m]}</label>)}</div>
            <h4>Comprobante externo</h4>
            <div className="cash-row"><span>{docFor(bill.id)?.tipo ?? 'Sin registrar'} {docFor(bill.id)?.numero}</span>
              <button className="link" onClick={() => openDoc(bill.id)}>Completar</button></div>
            <button disabled={!medium || disabled} onClick={() => medium && setConfirm({
              title: 'Confirmar cobro', label: 'Confirmar cobro', path: 'cobros', bill,
              data: { cuenta_id: bill.id, turno_id: shift.id, medio: medium, importe: bill.total, revision: bill.revision },
              info: methods[medium] + ' · ' + soles(bill.total) + '. Confirma solo si recibiste el pago íntegro. ' +
                (bill.mesa ? 'La mesa quedará libre.' : 'La cuenta se cerrará.'), success: 'Cobro registrado',
            })}>Revisar cobro · {soles(bill.total)}</button>
          </section>
        </>}
      </div>)}
    {data && manager && view === 'expense' && (!shift ? <p>No hay cajas abiertas.</p> :
      <form key={notice} className="paper cash-form" onSubmit={e => {
        const values = fields(e)
        const value = decimal(values.importe)
        const turn = data.turnos.find(t => t.id === Number(values.turno_id))!
        setConfirm({ path: 'gastos-menores', data: { ...values, turno_id: turn.id, importe: value },
          title: 'Registrar gasto menor', label: 'Registrar gasto', success: 'Gasto menor registrado',
          info: values.concepto + ' · ' + soles(value) + ' en efectivo · Turno ' + turn.numero + ' · ' + turn.cajero })
      }}>
        <h2>Gasto menor de caja</h2>
        <label>Caja abierta<select name="turno_id" required>{data.turnos.map(t =>
          <option key={t.id} value={t.id}>{t.fecha} · Turno {t.numero} · {t.cajero}</option>)}</select></label>
        <label>Categoría<input name="categoria" required maxLength={100} list="expense-categories" /></label>
        <datalist id="expense-categories">{data.categorias.map(c => <option key={c}>{c}</option>)}</datalist>
        <label>Concepto<input name="concepto" required maxLength={255} /></label>
        <div className="cash-row">
          <label>Importe en soles<input name="importe" required inputMode="decimal" pattern={amount} /></label>
          <label>Fecha<input name="fecha" type="date" required defaultValue={data.fecha} /></label>
        </div>
        <label>Código de comprobante<input name="codigo_comprobante" required maxLength={64} /></label>
        <button disabled={disabled}>Revisar gasto</button>
      </form>)}
    {data && manager && view === 'void' && (target ? <form className="paper cash-form" onSubmit={e => {
      const { motivo } = fields(e)
      const { cobro, cuenta } = target
      setConfirm(cobro ? { title: '¿Anular cobro ' + digits(cobro.id) + '?', label: 'Anular cobro',
        path: 'cobros/anular', data: { cobro_id: cobro.id, motivo }, success: 'Cobro anulado',
        info: motivo + '. Se conserva el cobro original. La cuenta seguirá cerrada. No se genera devolución.' }
        : { title: '¿Anular cuenta ' + digits(cuenta.id) + '?', label: cuenta.mesa ? 'Anular y liberar mesa' : 'Anular cuenta',
          path: 'cuentas/anular', data: { cuenta_id: cuenta.id, revision: cuenta.revision, motivo },
          info: motivo + '. La cuenta se cerrará sin ingreso.', success: 'Cuenta anulada' })
    }}>
      <small>{target.cobro ? 'Cobro ' + digits(target.cobro.id) + ' · ' + methods[target.cobro.medio] : 'Cuenta sin pago'}</small>
      <Detail bill={target.cuenta} />
      {!target.cobro && target.cuenta.preparando && <p role="alert">Hay pedidos en preparación.</p>}
      <label>Motivo obligatorio<input required name="motivo" maxLength={255} /></label>
      <footer><button className="link" type="button" onClick={() => setTarget(undefined)}>Volver</button>
        <button disabled={disabled || (!target.cobro && target.cuenta.preparando)}>Revisar anulación</button></footer>
    </form> : <div className="void-grid">
      <section className="paper operations"><h3>Cuentas sin pago</h3>
        {!data.cuentas.length && <p>No hay cuentas abiertas.</p>}
        {data.cuentas.map(c => <div className="cash-row" key={c.id}><span>{place(c)} · Cuenta {digits(c.id)} · {soles(c.total)}</span>
          <button className="link" disabled={disabled} onClick={() => setTarget({ cuenta: c })}>Revisar cuenta</button></div>)}
      </section>
      <div><form className="cash-row paper" onSubmit={e => void findPayment(Number(fields(e).id))}>
        <label>Número de cobro<input type="number" min="1" required name="id" /></label>
        <button disabled={disabled}>Buscar cobro</button>
      </form>{operations(data)}</div>
    </div>)}
    {confirm && <Modal close={() => setConfirm(undefined)}>
      <h2 id="cash-modal">{confirm.title}</h2>
      {confirm.bill && <Detail bill={confirm.bill} />}
      <p>{confirm.info}</p>
      <footer><button className="link" onClick={() => setConfirm(undefined)}>Volver</button>
        <button className="accept" disabled={disabled} onClick={() => void run(confirm)}>{confirm.label}</button></footer>
    </Modal>}
    {!manager && shift && bill && !voucher && view === 'accounts' &&
      <div className="receipt"><Logo /><h2>SAN RAFAEL</h2><Detail bill={bill} print /></div>}
  </main>
}
