import { api, ApiError } from '../../api/access'

export const storage = { REFRIGERADO: 'Refrigerado', CONGELADO: 'Congelado', SECO: 'Seco' }
export const units = { KG: 'kg', LITRO: 'L', UNIDAD: 'unid.', PAQUETE: 'paq.', CAJA: 'cajas' }
export const categories = {
  CARNES: 'Carnes', POLLO: 'Pollo', PESCADOS_MARISCOS: 'Pescados y mariscos', VERDURAS: 'Verduras',
  FRUTAS: 'Frutas', BEBIDAS: 'Bebidas', ABARROTES: 'Abarrotes', LIMPIEZA: 'Limpieza', OTROS: 'Otros',
}
export type Entry = { id: number; fecha: string; vence_el: string | null; restante: string
  dias: number | null; vencida: boolean; alerta: boolean }
export type Product = {
  id: number; nombre: string; categoria: keyof typeof categories; unidad: keyof typeof units
  clasificacion: keyof typeof storage; disponible: string; vencido: string; entradas: Entry[]; revision: string
}
export type Stock = { fecha: string; productos: Product[] }
export type Save = (path: string, data: object, message: string) => void
export const stock = () => api<Stock>('inventario')
export const date = (value: string | null) => value ? value.split('-').reverse().join('/') : 'Sin fecha'
export const show = (value: string) => value.replace('.', ',')
export function scaled(value: string) {
  const [whole, fraction = ''] = value.split('.')
  return BigInt(whole + fraction.padEnd(3, '0'))
}
export function format(value: bigint) {
  const text = String(value).padStart(4, '0')
  return text.slice(0, -3) + ',' + text.slice(-3)
}

const slot = (actor: number) => 'inventario:pendiente:' + actor
type Pending = { key: string; hash: string; created: number }
function pending(actor: number): Pending | null {
  return JSON.parse(localStorage.getItem(slot(actor)) || 'null')
}

async function lookup(actor: number, ref: Pending) {
  const { resultado } = await api<{ resultado: { resultado_id: number } | null }>('inventario/verificar', 'POST', {}, ref.key)
  if (!resultado) return null
  localStorage.removeItem(slot(actor))
  return resultado.resultado_id
}

const uncertain = 'Operación por verificar. Actualiza o reenvía los mismos datos. Comprueba el saldo antes de volver a entregar.'
export function verify(actor: number, review = false) {
  return navigator.locks.request(slot(actor), async () => {
    const ref = pending(actor)
    if (!ref) return ''
    const id = await lookup(actor, ref)
    if (id) return 'Operación confirmada · N.º ' + id
    if (review && Date.now() - ref.created > 30000 &&
      confirm('Sin confirmación. ¿Ya revisaste el inventario y deseas retirar el aviso? Esto no cancela la operación.')) {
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
      const result = await api<{ id: number }>('inventario' + path, path.startsWith('/productos/') ? 'PUT' : 'POST', data, ref.key)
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
