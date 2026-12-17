import { useState } from 'react'
import { Expenses } from './Expenses'
import { Reports } from './Reports'
import './finance.css'

type Page = 'Gastos' | 'Categorías' | 'Reportes'
type Props = { actor: number; admin: boolean; online: boolean; initial: 'Gastos' | 'Reportes' }
export function Finance({ actor, admin, online, initial }: Props) {
  const [page, go] = useState<Page>(initial)
  const pages: Page[] = admin ? ['Gastos', 'Categorías', 'Reportes'] : ['Reportes']
  return <div className="workspace finance">
    <nav><small>{admin ? 'Administración' : 'Gerencia'}</small>
      {pages.map(p => <button key={p} className={page === p ? '' : 'link'} onClick={() => go(p)}>{p}</button>)}
    </nav>
    <main>
      {!online && <p role="alert">Sin conexión al servidor local.</p>}
      {page === 'Reportes' ? <Reports admin={admin} online={online} /> :
        admin && <Expenses key={page} actor={actor} online={online} categories={page === 'Categorías'} />}
    </main>
  </div>
}
