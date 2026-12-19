import { Film, ImageIcon, Pencil, Plus, RefreshCw, Search, Sparkles, Star, Trash2 } from 'lucide-react'
import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ErrorBox, Pagination, Poster, Rating, Spinner } from '../../components/ui'
import { api, type AuditEntry, type MoviePage, type Stats, type SyncState } from '../../lib/api'
import { dateTime, displayTitle, genreLabel, number, year } from '../../lib/format'
import { useDebounced, useTitle } from '../../lib/hooks'

const ACTIONS: Record<string, string> = {
  login: 'Entrou no sistema',
  create_movie: 'Cadastrou filme',
  update_movie: 'Editou filme',
  delete_movie: 'Excluiu filme',
  sync_movie: 'Sincronizou filme',
  sync_all: 'Iniciou sincronização',
  upload_poster: 'Enviou pôster',
  change_password: 'Trocou a senha',
  semantic_rebuild: 'Atualizou o índice da busca inteligente',
}

export default function Dashboard() {
  useTitle('Administração')
  const [stats, setStats] = useState<Stats | null>(null)
  const [audit, setAudit] = useState<AuditEntry[]>([])

  const loadStats = useCallback(() => {
    api.stats().then(setStats).catch(() => {})
    api.audit(30).then(setAudit).catch(() => {})
  }, [])
  useEffect(loadStats, [loadStats])

  return (
    <div className="mx-auto max-w-7xl space-y-8 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-3xl font-bold">Administração</h1>
        <Link to="/admin/filmes/novo" className="btn-primary">
          <Plus className="size-4" aria-hidden /> Novo filme
        </Link>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard icon={<Film />} label="Filmes" value={number(stats?.total_movies)} />
        <StatCard icon={<ImageIcon />} label="Com pôster" value={number(stats?.with_poster)} total={stats?.total_movies} part={stats?.with_poster} />
        <StatCard icon={<RefreshCw />} label="Sincronizados" value={number(stats?.synced)} total={stats?.total_movies} part={stats?.synced} />
        <StatCard icon={<Star />} label="Nota média" value={stats?.avg_rating?.toFixed(2) ?? '-'} />
      </div>

      <SyncPanel stats={stats} onFinished={loadStats} />

      {stats?.semantic && <SemanticPanel stats={stats} onChanged={loadStats} />}

      <MoviesTable onChanged={loadStats} />

      <section className="card p-5">
        <h2 className="mb-4 text-lg font-semibold">Atividade recente</h2>
        {audit.length === 0 ? (
          <p className="text-sm text-ink-400">Nenhuma atividade registrada.</p>
        ) : (
          <ul className="divide-y divide-ink-700 text-sm">
            {audit.map((a) => (
              <li key={a.id} className="flex flex-wrap items-baseline gap-x-3 gap-y-1 py-2.5">
                <span className="w-32 shrink-0 text-xs tabular-nums text-ink-400">{dateTime(a.created_at)}</span>
                <span className="font-semibold">{a.username}</span>
                <span className="text-ink-300">{ACTIONS[a.action] ?? a.action}</span>
                {a.movie_id != null && (
                  <Link to={`/filme/${a.movie_id}`} className="text-gold-300 hover:underline">
                    {typeof a.details.title === 'string' ? a.details.title : `#${a.movie_id}`}
                  </Link>
                )}
                {a.action === 'update_movie' && a.details.changes != null && (
                  <span className="text-xs text-ink-400">
                    ({Object.keys(a.details.changes as object).join(', ')})
                  </span>
                )}
                <span className="ml-auto text-xs text-ink-600">{a.ip}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  )
}

function StatCard({ icon, label, value, part, total }: { icon: ReactNode; label: string; value: string; part?: number; total?: number }) {
  const pct = part != null && total ? Math.round((part / total) * 100) : null
  return (
    <div className="card p-5">
      <div className="flex items-center gap-2 text-ink-400 [&_svg]:size-4">
        {icon}
        <span className="text-xs font-medium uppercase tracking-wider">{label}</span>
      </div>
      <p className="mt-2 font-display text-3xl font-bold tabular-nums">{value}</p>
      {pct != null && (
        <div className="mt-3 flex items-center gap-2">
          <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-ink-700">
            <div className="h-full rounded-full bg-gold-400" style={{ width: `${pct}%` }} />
          </div>
          <span className="text-xs tabular-nums text-ink-400">{pct}%</span>
        </div>
      )}
    </div>
  )
}

function SyncPanel({ stats, onFinished }: { stats: Stats | null; onFinished: () => void }) {
  const [state, setState] = useState<SyncState | null>(null)
  const [error, setError] = useState<string | null>(null)
  const wasRunning = useRef(false)

  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>
    let alive = true
    const poll = async () => {
      try {
        const s = await api.syncStatus()
        if (!alive) return
        setState(s)
        if (wasRunning.current && !s.running) onFinished()
        wasRunning.current = s.running
        timer = setTimeout(poll, s.running ? 1500 : 10000)
      } catch {
        if (alive) timer = setTimeout(poll, 10000)
      }
    }
    void poll()
    return () => {
      alive = false
      clearTimeout(timer)
    }
  }, [onFinished])

  const start = async (onlyMissing: boolean) => {
    setError(null)
    try {
      const s = await api.startSync(onlyMissing)
      wasRunning.current = true
      setState(s)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const running = state?.running
  const pct = state && state.total ? Math.round((state.done / state.total) * 100) : 0
  const missing = stats ? stats.total_movies - stats.synced : null

  return (
    <section className="card p-5">
      <div className="flex flex-wrap items-start gap-4">
        <div className="mr-auto">
          <h2 className="text-lg font-semibold">Sincronização com o TMDB</h2>
          <p className="mt-1 max-w-xl text-sm text-ink-400">
            Baixa pôsteres e imagens de fundo, atualiza notas e traz título e sinopse em português.
            {missing != null && missing > 0 && ` ${number(missing)} filmes ainda não foram sincronizados.`}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button className="btn-primary" disabled={!!running || stats?.tmdb_configured === false} onClick={() => start(true)}>
            <RefreshCw className="size-4" aria-hidden /> Sincronizar pendentes
          </button>
          <button
            className="btn-ghost"
            disabled={!!running || stats?.tmdb_configured === false}
            onClick={() => {
              if (confirm('Sincronizar TODOS os filmes novamente? Isso pode levar vários minutos.')) void start(false)
            }}
          >
            Atualizar todos
          </button>
        </div>
      </div>

      {stats?.tmdb_configured === false && (
        <div className="mt-4">
          <ErrorBox>
            A chave do TMDB não está configurada. Defina <code>TMDB_API_KEY</code> em <code>backend/.env</code> e reinicie o servidor.
          </ErrorBox>
        </div>
      )}
      {error && (
        <div className="mt-4">
          <ErrorBox>{error}</ErrorBox>
        </div>
      )}

      {state && (state.running || state.finished_at) && (
        <div className="mt-5" aria-live="polite">
          <div className="mb-1.5 flex items-center gap-2 text-sm">
            {running && <Spinner className="size-4 text-gold-400" />}
            <span className={state.message.startsWith('Erro') ? 'text-red-300' : 'text-ink-300'}>{state.message}</span>
            <span className="ml-auto tabular-nums text-ink-400">
              {number(state.done)} / {number(state.total)}
              {state.errors > 0 && <span className="text-orange-300"> · {state.errors} erros</span>}
            </span>
          </div>
          <div className="h-2 overflow-hidden rounded-full bg-ink-700">
            <div className="h-full rounded-full bg-gold-400 transition-all duration-500" style={{ width: `${running ? pct : 100}%` }} />
          </div>
          {!running && state.finished_at && <p className="mt-1.5 text-xs text-ink-400">Terminou em {dateTime(state.finished_at)}</p>}
        </div>
      )}
    </section>
  )
}

function MoviesTable({ onChanged }: { onChanged: () => void }) {
  const [q, setQ] = useState('')
  const dq = useDebounced(q.trim())
  const [page, setPage] = useState(1)
  const [data, setData] = useState<MoviePage | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [reload, setReload] = useState(0)
  const [busyId, setBusyId] = useState<number | null>(null)

  useEffect(() => {
    const ctrl = new AbortController()
    setError(null)
    api
      .movies({ q: dq || undefined, page, page_size: 15, sort: 'popularity' }, ctrl.signal)
      .then(setData)
      .catch((e: Error) => !ctrl.signal.aborted && setError(e.message))
    return () => ctrl.abort()
  }, [dq, page, reload])

  const remove = async (id: number, title: string) => {
    if (!confirm(`Excluir "${title}"? Essa ação não pode ser desfeita.`)) return
    setBusyId(id)
    try {
      await api.deleteMovie(id)
      setReload((r) => r + 1)
      onChanged()
    } catch (e) {
      alert((e as Error).message)
    } finally {
      setBusyId(null)
    }
  }

  const sync = async (id: number) => {
    setBusyId(id)
    try {
      await api.syncMovie(id)
      setReload((r) => r + 1)
      onChanged()
    } catch (e) {
      alert((e as Error).message)
    } finally {
      setBusyId(null)
    }
  }

  return (
    <section className="card overflow-hidden">
      <div className="flex flex-wrap items-center gap-3 border-b border-ink-700 p-5">
        <h2 className="mr-auto text-lg font-semibold">Filmes</h2>
        <div className="relative w-full sm:w-72">
          <Search className="pointer-events-none absolute left-3 top-1/2 size-4 -translate-y-1/2 text-ink-400" aria-hidden />
          <input
            type="search"
            className="input pl-9"
            placeholder="Buscar por título ou diretor"
            aria-label="Buscar filmes"
            value={q}
            onChange={(e) => {
              setQ(e.target.value)
              setPage(1)
            }}
          />
        </div>
      </div>

      {error ? (
        <div className="p-5">
          <ErrorBox onRetry={() => setReload((r) => r + 1)}>{error}</ErrorBox>
        </div>
      ) : !data ? (
        <div className="flex justify-center p-10 text-ink-400">
          <Spinner className="size-6" />
        </div>
      ) : data.items.length === 0 ? (
        <p className="p-10 text-center text-sm text-ink-400">Nenhum filme encontrado.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-sm">
            <thead className="text-left text-xs uppercase tracking-wider text-ink-400">
              <tr>
                <th className="px-5 py-3 font-medium">Filme</th>
                <th className="hidden px-3 py-3 font-medium md:table-cell">Gêneros</th>
                <th className="px-3 py-3 font-medium">Nota</th>
                <th className="hidden px-3 py-3 font-medium sm:table-cell">Votos</th>
                <th className="px-5 py-3 text-right font-medium">Ações</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-700">
              {data.items.map((m) => {
                const title = displayTitle(m)
                return (
                  <tr key={m.id} className="hover:bg-ink-800/60">
                    <td className="px-5 py-2.5">
                      <div className="flex items-center gap-3">
                        <Poster src={m.poster_url} alt="" className="h-14 w-10 shrink-0 rounded-md [&_span]:hidden [&_svg]:size-4" />
                        <div className="min-w-0">
                          <Link to={`/filme/${m.id}`} className="line-clamp-1 font-semibold hover:text-gold-300">
                            {title}
                          </Link>
                          <p className="text-xs text-ink-400">
                            {year(m.release_date) ?? 's/ data'} · #{m.id}
                          </p>
                        </div>
                      </div>
                    </td>
                    <td className="hidden px-3 py-2.5 text-ink-300 md:table-cell">
                      <span className="line-clamp-1">{m.genres.map(genreLabel).join(', ') || '-'}</span>
                    </td>
                    <td className="px-3 py-2.5">
                      <Rating value={m.vote_average} count={m.vote_count} />
                    </td>
                    <td className="hidden px-3 py-2.5 tabular-nums text-ink-300 sm:table-cell">{number(m.vote_count)}</td>
                    <td className="px-5 py-2.5">
                      <div className="flex justify-end gap-1">
                        {busyId === m.id ? (
                          <Spinner className="m-2 size-4 text-ink-400" />
                        ) : (
                          <>
                            <IconBtn label="Sincronizar com o TMDB" onClick={() => sync(m.id)}>
                              <RefreshCw />
                            </IconBtn>
                            <Link to={`/admin/filmes/${m.id}`} className="rounded-lg p-2 text-ink-300 hover:bg-ink-700 hover:text-ink-100" title="Editar">
                              <Pencil className="size-4" />
                              <span className="sr-only">Editar {title}</span>
                            </Link>
                            <IconBtn label={`Excluir ${title}`} danger onClick={() => remove(m.id, title)}>
                              <Trash2 />
                            </IconBtn>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {data && data.pages > 1 && (
        <div className="border-t border-ink-700 p-4">
          <Pagination page={data.page} pages={data.pages} onChange={setPage} />
        </div>
      )}
    </section>
  )
}

function IconBtn({ label, onClick, danger, children }: { label: string; onClick: () => void; danger?: boolean; children: ReactNode }) {
  return (
    <button
      onClick={onClick}
      title={label}
      aria-label={label}
      className={`cursor-pointer rounded-lg p-2 [&_svg]:size-4 ${
        danger ? 'text-red-300/80 hover:bg-red-500/10 hover:text-red-300' : 'text-ink-300 hover:bg-ink-700 hover:text-ink-100'
      }`}
    >
      {children}
    </button>
  )
}

function SemanticPanel({ stats, onChanged }: { stats: Stats; onChanged: () => void }) {
  const s = stats.semantic
  const [busy, setBusy] = useState(false)

  // enquanto estiver indexando, atualiza o progresso
  useEffect(() => {
    if (!s.building) return
    const t = setTimeout(onChanged, 3000)
    return () => clearTimeout(t)
  }, [s.building, s.indexed, onChanged])

  const pct = s.total ? Math.round((s.indexed / s.total) * 100) : 0
  return (
    <section className="card p-5">
      <div className="flex flex-wrap items-start gap-4">
        <div className="mr-auto">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Sparkles className="size-4 text-gold-400" aria-hidden /> Busca inteligente
          </h2>
          <p className="mt-1 max-w-xl text-sm text-ink-400">
            Permite buscar por descrição (“brinquedos que andam e falam”) e mostra filmes parecidos. O índice se atualiza
            sozinho após edições e sincronizações.
          </p>
        </div>
        <button
          className="btn-ghost"
          disabled={busy || s.building || !s.enabled}
          onClick={async () => {
            setBusy(true)
            try {
              await api.semanticRebuild()
              onChanged()
            } finally {
              setBusy(false)
            }
          }}
        >
          <RefreshCw className={`size-4 ${s.building ? 'animate-spin' : ''}`} aria-hidden /> Atualizar índice
        </button>
      </div>
      <div className="mt-4" aria-live="polite">
        <div className="mb-1.5 flex items-center gap-2 text-sm">
          <span className={s.error ? 'text-red-300' : s.ready && !s.building ? 'text-emerald-400' : 'text-ink-300'}>
            {!s.enabled ? 'Desativada (SEMANTIC_SEARCH=false)' : s.error ? `Erro: ${s.error}` : s.message || 'Aguardando'}
          </span>
          <span className="ml-auto tabular-nums text-ink-400">
            {number(s.indexed)} / {number(s.total)} filmes
          </span>
        </div>
        <div className="h-2 overflow-hidden rounded-full bg-ink-700">
          <div className="h-full rounded-full bg-gold-400 transition-all duration-500" style={{ width: `${pct}%` }} />
        </div>
      </div>
    </section>
  )
}
