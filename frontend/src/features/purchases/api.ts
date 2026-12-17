import { api, ApiError } from '../../api/access'

export type Product = { id: number; nombre: string; unidad: string; clasificacion: string }
export type Need = { id: number; producto_id: number; cantidad: string }
export type Line = Need & {
  necesidad_id?: number | null
  proveedor: string; precio_manual: string | null; importe_manual: string | null
  recepcion_id?: number; recibida?: string; aceptada?: string; faltante?: string; devuelta?: string
  motivo_devolucion?: string; observacion_faltante?: string; vence_el?: string
}
export type Order = {
  id: number; fecha: string; lineas: Line[]; estado: 'PAGADA' | 'PENDIENTE_DE_PAGO'
  total_manual: string | null; medio: string | null; pagada_en: string | null
}
export type Panel = { fecha: string; hoy: string; productos: Product[]; compras: Order[]; necesidades: Need[] }
export type Save = (path: string, data: object, message: string, review?: string) => void
export const panel = (date: string) => api<Panel>('compras' + (date ? '?fecha=' + date : ''))
export const decimal = (value: string) => value.replace(',', '.')
export const show = (value: string) => value.replace('.', ',')
export const qty = String.raw`(0|[1-9][0-9]{0,10})([.,][0-9]{1,3})?`
export const money = String.raw`(0|[1-9][0-9]{0,11})([.,][0-9]{1,2})?`
export const price = String.raw`(0|[1-9][0-9]{0,11})([.,][0-9]{1,4})?`

// La clave sobrevive a una recarga. No se persisten importes ni el documento.
const slot = (actor: number) => 'compras:pendiente:' + actor
type Pending = { key: string; hash: string; created: number }
function pending(actor: number): Pending | null {
  return JSON.parse(localStorage.getItem(slot(actor)) || 'null')
}

async function lookup(actor: number, ref: Pending) {
  const { resultado } = await api<{ resultado: { resultado_id: number } | null }>('compras/verificar', 'POST', {}, ref.key)
  if (!resultado) return null
  localStorage.removeItem(slot(actor))
  return resultado.resultado_id
}

const uncertain = 'Operación por verificar. Actualiza o reenvía los mismos datos. No repitas el desembolso.'
export function verify(actor: number, review = false) {
  return navigator.locks.request(slot(actor), async () => {
    const ref = pending(actor)
    if (!ref) return ''
    const id = await lookup(actor, ref)
    if (id) return 'Operación confirmada · N.º ' + id
    if (review && Date.now() - ref.created > 30000 &&
      confirm('Sin confirmación. ¿Ya revisaste el documento y deseas retirar el aviso? Esto no cancela la operación.')) {
      localStorage.removeItem(slot(actor))
      return 'Aviso retirado tras revisión.'
    }
    return uncertain
  })
}

export class DuplicateReview extends Error {
  constructor(message: string, public revision: string) { super(message) }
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
      const result = await api<{ id: number }>('compras' + path, 'POST', data, ref.key)
      localStorage.removeItem(slot(actor))
      return result.id
    } catch (error) {
      if (error instanceof ApiError && error.status >= 400 && error.status < 500) {
        localStorage.removeItem(slot(actor))
        const revision = error.errors.revision_duplicado?.[0]
        if (revision) throw new DuplicateReview(error.errors.compra[0], revision)
        throw new Error(error.errors.compra?.[0] || error.message)
      }
      throw new Error(uncertain)
    }
  })
}
