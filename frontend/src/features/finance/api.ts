import { api, ApiError } from '../../api/access'

export type Category = { id: number; nombre: string; revision: string }
export const types = { GENERAL: 'General', EXTRAORDINARIO: 'Extraordinario', MENOR_CAJA: 'Menor de caja' }
export type Expense = {
  id: number; concepto: string; categoria_id: number; tipo: keyof typeof types; importe: string
  codigo_comprobante: string; fecha: string; estado: 'PAGADO' | 'PENDIENTE'
  pagado_el: string | null; medio: string | null; revision: string
}
export type Panel = { hoy: string; gastos: Expense[]; categorias: Category[] }
export type Report = {
  titulo: string; periodo: string; nota: string; proveedor: string; hoy: string
  totales: Record<string, string | number>
  secciones: { titulo: string; columnas: string[]; filas: (string | number)[][]; numeros: number[] }[]
}
export const display = (value: string | number) => String(value).replace('.', ',')
export const date = (day: string) => day.split('-').reverse().join('/')
export const panel = () => api<Panel>('gastos')
export const query = (name: string, filters: string) => api<Report>('reportes/' + name + filters)

const slot = (actor: number) => 'gastos:pendiente:' + actor
type Pending = { key: string; hash: string; created: number }
function pending(actor: number): Pending | null {
  return JSON.parse(localStorage.getItem(slot(actor)) || 'null')
}

async function lookup(actor: number, ref: Pending) {
  const { resultado } = await api<{ resultado: { resultado_id: number } | null }>('gastos/verificar', 'POST', {}, ref.key)
  if (!resultado) return null
  localStorage.removeItem(slot(actor))
  return resultado.resultado_id
}

const uncertain = 'Operación por verificar. Actualiza o reenvía los mismos datos. Revisa el gasto antes de repetir un pago.'
export function verify(actor: number, review = false) {
  return navigator.locks.request(slot(actor), async () => {
    const ref = pending(actor)
    if (!ref) return ''
    const id = await lookup(actor, ref)
    if (id) return 'Operación confirmada · N.º ' + id
    if (review && Date.now() - ref.created > 30000 &&
      confirm('Sin confirmación. ¿Ya revisaste los gastos y deseas retirar el aviso? Esto no cancela la operación.')) {
      localStorage.removeItem(slot(actor))
      return 'Aviso retirado tras revisión.'
    }
    return uncertain
  })
}

export function submit(actor: number, path: string, data: object) {
  return navigator.locks.request(slot(actor), async () => {
    const previous = pending(actor)
    const bytes = new TextEncoder().encode(JSON.stringify([path, data]))
    const hash = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))).join('-')
    if (previous) {
      const id = await lookup(actor, previous)
      if (id) throw new Error('Operación ya confirmada · N.º ' + id + '. Actualiza la lista.')
      if (hash !== previous.hash) throw new Error(uncertain)
    }
    const ref = previous ?? { key: crypto.randomUUID().replaceAll('-', ''), hash, created: Date.now() }
    localStorage.setItem(slot(actor), JSON.stringify(ref))
    try {
      const result = await api<{ id: number }>('gastos' + path, /\d$/.test(path) ? 'PUT' : 'POST', data, ref.key)
      localStorage.removeItem(slot(actor))
      return result.id
    } catch (error) {
      if (error instanceof ApiError && error.status >= 400 && error.status < 500) {
        localStorage.removeItem(slot(actor))
        throw new Error(Object.values(error.errors).flat()[0] || error.message)
      }
      throw new Error(uncertain)
    }
  })
}
