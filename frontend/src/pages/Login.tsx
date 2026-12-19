import { Lock } from 'lucide-react'
import { useState } from 'react'
import { Navigate, useLocation, useNavigate } from 'react-router-dom'
import { ErrorBox, Spinner } from '../components/ui'
import { useAuth } from '../lib/auth'
import { useTitle } from '../lib/hooks'

export default function Login() {
  useTitle('Entrar')
  const { user, login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const from = (location.state as { from?: string } | null)?.from || '/admin'
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (user) return <Navigate to={from} replace />

  return (
    <div className="mx-auto flex max-w-sm flex-col px-4 py-16 sm:py-24">
      <div className="mx-auto mb-6 grid size-12 place-items-center rounded-2xl bg-gold-400/15 text-gold-400">
        <Lock className="size-6" aria-hidden />
      </div>
      <h1 className="text-center text-2xl font-bold">Área administrativa</h1>
      <p className="mt-2 text-center text-sm text-ink-400">Acesso restrito a administradores.</p>

      <form
        className="card mt-8 space-y-4 p-6"
        onSubmit={async (e) => {
          e.preventDefault()
          setBusy(true)
          setError(null)
          try {
            await login(username, password)
            navigate(from, { replace: true })
          } catch (err) {
            setError((err as Error).message)
            setPassword('')
          } finally {
            setBusy(false)
          }
        }}
      >
        <label className="block">
          <span className="label">Usuário</span>
          <input
            className="input"
            autoComplete="username"
            autoFocus
            required
            maxLength={50}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
          />
        </label>
        <label className="block">
          <span className="label">Senha</span>
          <input
            className="input"
            type="password"
            autoComplete="current-password"
            required
            maxLength={256}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        {error && <ErrorBox>{error}</ErrorBox>}
        <button className="btn-primary w-full" disabled={busy}>
          {busy && <Spinner className="size-4" />} Entrar
        </button>
      </form>
    </div>
  )
}
