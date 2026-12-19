import { Check, KeyRound } from 'lucide-react'
import { useState } from 'react'
import { ErrorBox, Spinner } from '../../components/ui'
import { api } from '../../lib/api'
import { useAuth } from '../../lib/auth'
import { dateTime } from '../../lib/format'
import { useTitle } from '../../lib/hooks'

const RULES: [string, (p: string) => boolean][] = [
  ['Pelo menos 10 caracteres', (p) => p.length >= 10],
  ['Letra minúscula', (p) => /[a-z]/.test(p)],
  ['Letra maiúscula', (p) => /[A-Z]/.test(p)],
  ['Número', (p) => /\d/.test(p)],
  ['Símbolo', (p) => /[^A-Za-z0-9]/.test(p)],
]

export default function Account() {
  useTitle('Minha conta')
  const { user } = useAuth()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [done, setDone] = useState(false)

  const valid = RULES.every(([, ok]) => ok(next)) && next === confirm

  return (
    <div className="mx-auto max-w-md px-4 py-12">
      <h1 className="text-3xl font-bold">Minha conta</h1>
      <p className="mt-2 text-sm text-ink-400">
        Conectado como <strong className="text-ink-100">{user?.username}</strong>
        {user?.is_admin && ' (administrador)'}. Último acesso: {dateTime(user?.last_login ?? null)}.
      </p>

      <form
        className="card mt-8 space-y-4 p-6"
        onSubmit={async (e) => {
          e.preventDefault()
          if (!valid) return
          setBusy(true)
          setError(null)
          setDone(false)
          try {
            await api.changePassword(current, next)
            setDone(true)
            setCurrent('')
            setNext('')
            setConfirm('')
          } catch (err) {
            setError((err as Error).message)
          } finally {
            setBusy(false)
          }
        }}
      >
        <h2 className="flex items-center gap-2 text-lg font-semibold">
          <KeyRound className="size-5 text-gold-400" aria-hidden /> Trocar senha
        </h2>
        <label className="block">
          <span className="label">Senha atual</span>
          <input className="input" type="password" autoComplete="current-password" required value={current} onChange={(e) => setCurrent(e.target.value)} />
        </label>
        <label className="block">
          <span className="label">Nova senha</span>
          <input className="input" type="password" autoComplete="new-password" required maxLength={256} value={next} onChange={(e) => setNext(e.target.value)} />
        </label>
        <ul className="grid grid-cols-2 gap-1 text-xs">
          {RULES.map(([label, ok]) => (
            <li key={label} className={ok(next) ? 'text-emerald-400' : 'text-ink-400'}>
              <Check className={`mr-1 inline size-3 ${ok(next) ? '' : 'opacity-30'}`} aria-hidden />
              {label}
            </li>
          ))}
        </ul>
        <label className="block">
          <span className="label">Confirme a nova senha</span>
          <input className="input" type="password" autoComplete="new-password" required value={confirm} onChange={(e) => setConfirm(e.target.value)} />
          {confirm && confirm !== next && <span className="mt-1 block text-xs text-red-300">As senhas não conferem.</span>}
        </label>
        {error && <ErrorBox>{error}</ErrorBox>}
        {done && (
          <p className="rounded-lg bg-emerald-500/10 px-3 py-2 text-sm text-emerald-300" role="status">
            Senha alterada. As outras sessões abertas foram encerradas.
          </p>
        )}
        <button className="btn-primary w-full" disabled={busy || !valid || !current}>
          {busy && <Spinner className="size-4" />} Salvar nova senha
        </button>
      </form>
    </div>
  )
}
