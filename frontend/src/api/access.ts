export const roles = {
  ADMINISTRADOR: 'Administrador', GERENTE: 'Gerente', CAJERO: 'Cajero',
  ATENCION: 'Atención', COCINA: 'Cocina',
}
export type Identity = { id: number; nombre: string; login: string; cargo: keyof typeof roles }
export type Account = Identity & { activo: boolean; creado_en: string | null }
export type Session = { usuario: Identity | null; csrf: string; segundos: number }

export class ApiError extends Error {
  constructor(message: string, public status = 0, public errors: Record<string, string[]> = {}) {
    super(message)
  }
}

let csrf = ''
let queue = Promise.resolve()
export function api<T>(path: string, method = 'GET', data?: object, key?: string): Promise<T> {
  // Serializar también el sondeo para no restaurar cookies previas a un cambio de sesión.
  const request = queue.then(async () => {
    try {
      const response = await fetch('/api/' + path, {
        method, cache: 'no-store', credentials: 'same-origin', signal: AbortSignal.timeout(10000),
        headers: { Accept: 'application/json', ...(data instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
          'X-CSRF-TOKEN': csrf, ...(key ? { 'Idempotency-Key': key } : {}) },
        body: data instanceof FormData ? data : data && JSON.stringify(data),
      })
      const body = await response.json()
      if (!response.ok) throw new ApiError(body.message, response.status, body.errors)
      if (body.csrf) csrf = body.csrf
      return body as T
    } catch (error) {
      if (error instanceof ApiError) throw error
      throw new ApiError('Sin conexión al servidor local.')
    }
  })
  queue = request.then(() => {}, () => {})
  return request
}
