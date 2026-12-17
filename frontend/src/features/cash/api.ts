import { api, ApiError } from '../../api/access'

export const methods = { EFECTIVO: 'Efectivo', YAPE: 'Yape', PLIN: 'Plin', TARJETA: 'Tarjeta' }
export type Medium = keyof typeof methods
type Line = { id: number; cantidad: number; nombre: string; precio_unitario: string; importe: string }
type Order = { id: number; estado_cocina: string; observacion?: string; lineas: Line[]; subtotal: string }
export type Bill = {
  id: number; mesa: number | null; modalidad: 'RECOJO' | 'MESA' | 'DELIVERY'; mozo: string
  abierta_en: string; pedidos: Order[]; revision: string; total: string; preparando: boolean; borrador: boolean
}
export type Payment = {
  id: number; turno_id: number; cuenta_id: number; medio: Medium; importe: string
  cobrado_en: string; anulado_en: string | null
}
export type Document = { cuenta_id: number; tipo: string; numero?: string; ruc?: string; razon_social?: string }
export type Panel = {
  fecha: string
  turnos: { id: number; cajero: string; numero: number; fecha: string; abierto_en: string }[]
  cuentas: Bill[]; cobros: Payment[]; comprobantes: Document[]; categorias: string[]
  gastos: { id: number; fecha: string; turno_id: number; concepto: string; importe: string }[]
}
export type Intent = { path: string; data: Record<string, string | number>; success: string }
export type Ref = { key: string; path: string; id?: number | string; created: number }
export const panel = () => api<Panel>('caja')
export const payment = (id: number) => api<{ cobro: Payment; cuenta: Bill }>('caja/cobros/' + id)

// Una sola operación pendiente por usuario en este navegador, incluso entre pestañas.
export function reference(actor: number, change?: Ref | string): Promise<Ref | undefined> {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open('sr-caja', 1)
    open.onupgradeneeded = () => open.result.createObjectStore('pendientes')
    open.onerror = () => reject(open.error)
    open.onsuccess = () => {
      const db = open.result
      const tx = db.transaction('pendientes', change ? 'readwrite' : 'readonly')
      const store = tx.objectStore('pendientes')
      const read = store.get(actor)
      read.onsuccess = () => {
        if (typeof change === 'string' && read.result?.key === change) store.delete(actor)
        if (typeof change === 'object') store.add(change, actor)
      }
      tx.oncomplete = () => { db.close(); resolve(read.result) }
      tx.onabort = () => { db.close(); reject(tx.error) }
    }
  })
}

export async function verify(actor: number, ref: Ref) {
  const response = await api<{ resultado: { resultado_id: number } | null }>('caja/verificar', 'POST', {}, ref.key)
  if (response.resultado) await reference(actor, ref.key)
  return response.resultado
}

export async function submit(actor: number, intent: Intent, ref: Ref) {
  try {
    const result = await api<{ id: number }>('caja/' + intent.path, 'POST', intent.data, ref.key)
    await reference(actor, ref.key)
    return result
  } catch (error) {
    if (error instanceof ApiError && error.status >= 400 && error.status < 500) await reference(actor, ref.key)
    throw error
  }
}
