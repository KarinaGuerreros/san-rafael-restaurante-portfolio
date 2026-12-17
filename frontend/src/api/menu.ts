import { api } from './access'

export type Kind = 'PLATO' | 'ADICIONAL'
export type Item = {
  id: number; tipo: Kind; nombre: string; descripcion: string | null; categoria: string | null
  precio: string; disponible: boolean; foto: string | null; revision: string
}
export type MenuData = { categorias: string[]; articulos: Item[] }

export const menuApi = {
  list: () => api<MenuData>('carta'),
  available: (id: number) => api<Item>('carta/' + id + '/disponible'),
  save: (data: FormData, key: string, id?: number) =>
    api<{ id: number }>(id ? 'carta/' + id : 'carta', 'POST', data, key),
  toggle: (item: Item, key: string) =>
    api('carta/' + item.id + '/disponibilidad', 'PATCH',
      { disponible: !item.disponible, revision: item.revision }, key),
}

export function decimal(value: string) {
  const [whole, fraction = ''] = value.replace(',', '.').split('.')
  return whole + '.' + fraction.padEnd(2, '0')
}

export function soles(value: string) {
  return 'S/ ' + decimal(value).replace('.', ',')
}
