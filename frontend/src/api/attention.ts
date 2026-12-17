import { api, ApiError } from './access'

export type Table = {
  id: number; numero: number; estado: 'DISPONIBLE' | 'OCUPADA'
  inicio: string | null; mozo: string | null; cuenta_id: number | null
}
export type Line = { articulo_id: number; cantidad: number; nombre: string; precio_unitario: string }
export type Order = {
  id: number; version: number; lineas: Line[]; observacion: string | null
  estado_cocina: 'EN_PREPARACION' | 'LISTO' | 'CANCELADO' | null; enviado_en: string | null
}
export type Account = {
  id: number; modalidad: 'MESA' | 'RECOJO' | 'DELIVERY'; mesa_id: number | null
  pedidos: Order[]; inicio: string; nombre_entrega?: string; telefono?: string; direccion?: string
}
export type Room = { ahora: number; mesas: Table[]; cuentas: Account[] }
export type Delivery = { nombre_entrega: string; telefono: string; direccion: string }
export type Intent = { path: string; method: 'PUT' | 'POST'; body: object }
type Reference = { key: string; path: string; method: string; version?: number; created: number }
export const room = () => api<Room>('atencion')

// Nunca persistir en el navegador las líneas, observaciones o datos del cliente.
function reference(actor: number, value?: Reference | string): Promise<Reference | undefined> {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open('sr-atencion', 1)
    open.onupgradeneeded = () => open.result.createObjectStore('pendientes')
    open.onerror = () => reject(open.error)
    open.onsuccess = () => {
      const db = open.result
      const tx = db.transaction('pendientes', value === undefined ? 'readonly' : 'readwrite')
      const store = tx.objectStore('pendientes')
      const request = typeof value === 'object' ? store.add(value, actor) : store.get(actor)
      if (typeof value === 'string') {
        request.onsuccess = () => {
          if (request.result?.key === value) store.delete(actor)
        }
      }
      tx.oncomplete = () => { db.close(); resolve(value === undefined ? request.result : undefined) }
      tx.onabort = () => { db.close(); reject(tx.error) }
    }
  })
}

export async function pending(actor: number) {
  const ref = await reference(actor)
  if (!ref) return
  const { resultado } = await api<{ resultado: { resultado_id: number } | null }>(
    'atencion/verificar', 'POST', {}, ref.key)
  if (resultado) await reference(actor, ref.key)
  else return ref
}

export function newKey() {
  return Array.from(crypto.getRandomValues(new Uint8Array(16)),
    value => value.toString(16).padStart(2, '0')).join('')
}

export async function acknowledge(actor: number, key: string) {
  await reference(actor, key)
}

export async function write(actor: number, intent: Intent, key: string, retry: boolean) {
  if (!retry) await reference(actor, { key, path: intent.path, method: intent.method, created: Date.now(),
    version: 'version' in intent.body ? Number(intent.body.version) : undefined })
  try {
    const result = await api<{ id: number }>('atencion/' + intent.path, intent.method, intent.body, key)
    await reference(actor, key)
    return result.id
  } catch (e) {
    if (e instanceof ApiError && e.status >= 400 && e.status < 500) await reference(actor, key)
    throw e
  }
}
