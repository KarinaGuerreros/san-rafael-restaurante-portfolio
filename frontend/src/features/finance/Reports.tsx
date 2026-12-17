import { useEffect, useRef, useState } from 'react'
import { display, query, type Report } from './api'

const shared = { ventas: 'Ventas', compras: 'Compras', ingresos: 'Ingresos' }
const all = { resumen: 'Resumen de ingresos y gastos', ...shared, gastos: 'Gastos',
  existencias: 'Existencias', vencimientos: 'Vencimientos' }

function startOfWeek(today: string) {
  const d = new Date(today + 'T00:00:00Z')
  d.setUTCDate(d.getUTCDate() - (d.getUTCDay() + 6) % 7)
  return d.toISOString().slice(0, 10)
}

function Results({ report }: { report: Report }) {
  const totals = Object.entries(report.totales)
  const sections = report.secciones.filter(s => s.filas.length)
  return <>
    <p>{report.periodo}{report.proveedor && ' · Proveedor · ' + report.proveedor}</p>
    {totals.length > 0 && <div className="cards">
      {totals.map(([key, value]) => <article key={key}>
        {key.replace(' (S/)', '')}<b>{key.endsWith('(S/)') && 'S/ '}{display(value)}</b>
      </article>)}
    </div>}
    <p>{report.nota}</p>
    {!sections.length && <p role="status">No hay operaciones en este intervalo.</p>}
    {sections.map(s => <section key={s.titulo}>
      <h2>{s.titulo}</h2>
      <div className={s.columnas.length > 6 ? 'wide' : ''}>
        <table><thead><tr>{s.columnas.map(h => <th key={h}>{h}</th>)}</tr></thead>
          <tbody>{s.filas.map((row, i) => <tr key={i}>
            {row.map((value, j) => <td key={j} data-label={s.columnas[j]} className={s.numeros.includes(j) ? 'amount' : ''}>
              {s.numeros.includes(j) ? display(value) : value}
            </td>)}
          </tr>)}</tbody>
        </table>
      </div>
    </section>)}
  </>
}

export function Reports({ admin, online }: { admin: boolean; online: boolean }) {
  const [name, setName] = useState(admin ? 'resumen' : 'ventas')
  const [today, setToday] = useState('')
  const [from, start] = useState('')
  const [to, end] = useState('')
  const [compare, setCompare] = useState('semanal')
  const [provider, search] = useState('')
  const [result, set] = useState<{ report: Report; path: string }>()
  const [error, fail] = useState('')
  const [busy, working] = useState(false)
  const version = useRef(0)
  const warehouse = name === 'existencias' || name === 'vencimientos'
  const options: Record<string, string> = admin ? all : shared

  function filters(first: string, last: string, type: string) {
    const params = new URLSearchParams()
    if (first && last) { params.set('desde', first); params.set('hasta', last) }
    if (type === 'compras' && provider.trim()) params.set('proveedor', provider.trim())
    params.set('comparar', compare)
    return '?' + params.toString()
  }

  async function apply(type: string, first: string, last: string) {
    if ((first || last) && (!first || !last || first > last)) {
      fail('Indica ambas fechas, con la inicial anterior o igual a la final.')
      return
    }
    const current = ++version.current
    working(true)
    fail('')
    set(undefined)
    const warehouseReport = type === 'existencias' || type === 'vencimientos'
    try {
      const report = await query(type, filters(first, last, type))
      if (current !== version.current) return
      setToday(report.hoy)
      const day = warehouseReport ? '' : report.hoy
      start(first || day)
      end(last || day)
      set({ report, path: filters(first || day, last || day, type) })
    } catch (e) {
      if (current === version.current) fail((e as Error).message)
    } finally {
      if (current === version.current) working(false)
    }
  }
  useEffect(() => { void apply(name, '', '') }, [])

  async function download(format: string) {
    if (!result) return
    working(true)
    fail('')
    try {
      const response = await fetch('/api/reportes/' + name + '/' + format + result.path,
        { credentials: 'same-origin', cache: 'no-store' })
      if (!response.ok) throw new Error()
      const url = URL.createObjectURL(await response.blob())
      const link = document.createElement('a')
      link.href = url
      link.download = 'san-rafael-' + name + '.' + format
      link.click()
      setTimeout(() => URL.revokeObjectURL(url), 60000)
    } catch {
      fail('No se pudo exportar. Verifica tu sesión y vuelve a consultar.')
    } finally { working(false) }
  }

  const ready = online && !busy && !!result && result.path === filters(from, to, name) && !!from === !!to
  return <>
    <div className="heading">
      <h1>{result?.report.titulo ?? options[name]}</h1>
      <div className="controls">
        <button className="outline" disabled={!ready} onClick={() => download('xlsx')}>Excel</button>
        <button className="outline" disabled={!ready} onClick={() => download('pdf')}>PDF</button>
      </div>
    </div>
    <form onSubmit={event => { event.preventDefault(); void apply(name, from, to) }}>
      <fieldset disabled={!online || busy}>
        <div className="controls filters">
          <label>Reporte<select name="reporte" value={name} onChange={e => {
            const next = e.target.value
            const reset = warehouse || ['existencias','vencimientos'].includes(next)
            setName(next)
            void apply(next, reset ? '' : from, reset ? '' : to)
          }}>{Object.entries(options).map(([id, title]) => <option key={id} value={id}>{title}</option>)}</select></label>
          <label>Desde<input type="date" name="desde" required={!warehouse || !!to} value={from} onChange={e => start(e.target.value)} /></label>
          <label>Hasta<input type="date" name="hasta" required={!warehouse || !!from} value={to} onChange={e => end(e.target.value)} /></label>
          {!warehouse && <label>Comparación<select name="comparar" value={compare} onChange={e => setCompare(e.target.value)}>
            <option value="semanal">Semanal</option><option value="mensual">Mensual</option>
          </select></label>}
          {name === 'compras' && <label>Proveedor<input name="proveedor" maxLength={160} value={provider}
            placeholder="Nombre del proveedor" onChange={e => search(e.target.value)} /></label>}
          <button>Aplicar fechas</button>
        </div>
        {today && <div className="controls shortcuts">
          {Object.entries({ Hoy: today, 'Esta semana': startOfWeek(today), 'Este mes': today.slice(0, 8) + '01' }).map(([label, first]) =>
            <button type="button" className="link" key={label} onClick={() => apply(name, first, today)}>{label}</button>)}
          {warehouse && <button type="button" className="link" onClick={() => apply(name, '', '')}>Todas las fechas</button>}
        </div>}
      </fieldset>
    </form>
    {error && <p role="alert">{error}</p>}
    {busy && <p role="status">Procesando…</p>}
    {result && <Results report={result.report} />}
  </>
}
