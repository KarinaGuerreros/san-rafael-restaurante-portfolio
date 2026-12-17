import { api, ApiError } from '../../api/access'

export type State = 'LISTO' | 'CANCELADO'
type Action = { id: number; version: number; estado: State; key: string }

// Guardar solo referencias de reintento. Nunca reejecutar una transición al iniciar sesión.
function reference(order: Action, remove: boolean): Promise<Action> {
  return new Promise((resolve, reject) => {
    const open = indexedDB.open('sr-cocina', 1)
    open.onupgradeneeded = () => open.result.createObjectStore('pendientes')
    open.onerror = () => reject(open.error)
    open.onsuccess = () => {
      const db = open.result
      const tx = db.transaction('pendientes', 'readwrite')
      const store = tx.objectStore('pendientes')
      const read = store.get(order.id)
      let action = order
      read.onsuccess = () => {
        const prior: Action | undefined = read.result
        if (remove) {
          if (prior?.key === order.key) store.delete(order.id)
        } else if (prior && prior.version === order.version && prior.estado === order.estado) {
          action = prior
        } else store.put(order, order.id)
      }
      tx.oncomplete = () => { db.close(); resolve(action) }
      tx.onabort = () => { db.close(); reject(tx.error) }
    }
  })
}

export async function resolveOrder(id: number, version: number, estado: State) {
  const action = await reference({ id, version, estado, key: crypto.randomUUID().replaceAll('-', '') }, false)
  try {
    const result = await api<{ segundos: number }>('cocina/pedidos/' + id, 'POST', { estado, version }, action.key)
    await reference(action, true)
    return result
  } catch (error) {
    if (error instanceof ApiError && error.status >= 400 && error.status < 500) await reference(action, true)
    throw error
  }
}
