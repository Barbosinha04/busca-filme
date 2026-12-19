import { Link } from 'react-router-dom'
import { useTitle } from '../lib/hooks'

export default function NotFound() {
  useTitle('Página não encontrada')
  return (
    <div className="mx-auto max-w-md px-4 py-24 text-center">
      <p className="font-display text-7xl font-bold text-gold-400">404</p>
      <h1 className="mt-4 text-2xl font-bold">Página não encontrada</h1>
      <p className="mt-2 text-ink-400">Essa cena foi cortada na edição.</p>
      <Link to="/" className="btn-primary mt-8">
        Voltar para o início
      </Link>
    </div>
  )
}
