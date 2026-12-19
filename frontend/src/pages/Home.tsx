import { ArrowDownWideNarrow, ArrowUpNarrowWide, Search, SlidersHorizontal, Sparkles, X } from 'lucide-react'
import { AnimatePresence, motion } from 'motion/react'
import { useEffect, useMemo, useRef, useState, type ReactNode } from 'react'
import { useSearchParams } from 'react-router-dom'
import { MovieCard, MovieCardSkeleton } from '../components/MovieCard'
import { Empty, ErrorBox, Pagination } from '../components/ui'
import { api, type Interpretation, type MoviePage, type MovieQuery, type SortKey, type Stats } from '../lib/api'
import { genreLabel, number } from '../lib/format'
import { useDebounced, useTitle } from '../lib/hooks'

const SORTS: { value: SortKey; label: string }[] = [
  { value: 'relevance', label: 'Relevância' },
  { value: 'popularity', label: 'Popularidade' },
  { value: 'rating', label: 'Nota' },
  { value: 'votes', label: 'Nº de votos' },
  { value: 'year', label: 'Ano' },
  { value: 'title', label: 'Título' },
]

const RATINGS = [0, 5, 6, 7, 8]

const EXAMPLES = [
  'brinquedos que andam e falam',
  'filmes de terror',
  'menino bruxo numa escola de magia',
  'melhores filmes de guerra',
  'comédia romântica',
  'navio que afunda após bater num iceberg',
]

const int = (v: string | null) => {
  const n = v ? parseInt(v, 10) : NaN
  return Number.isFinite(n) ? n : undefined
}

export default function Home() {
  useTitle(null)
  const [params, setParams] = useSearchParams()
  const [genres, setGenres] = useState<string[]>([])
  const [stats, setStats] = useState<Stats | null>(null)
  const [data, setData] = useState<MoviePage | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [reload, setReload] = useState(0)
  const [showFilters, setShowFilters] = useState(false)
  const topRef = useRef<HTMLDivElement>(null)

  const urlQ = params.get('q') ?? ''
  const [text, setText] = useState(urlQ)
  const debounced = useDebounced(text.trim())

  const smart = params.get('exato') !== '1'
  const defaultSort: SortKey = urlQ && smart ? 'relevance' : 'popularity'

  const query: MovieQuery = useMemo(
    () => ({
      q: urlQ || undefined,
      smart,
      genre: params.get('genero') || undefined,
      sort: (params.get('ordem') as SortKey) || defaultSort,
      order: params.get('dir') === 'asc' ? 'asc' : 'desc',
      min_rating: int(params.get('nota')),
      year_from: int(params.get('de')),
      year_to: int(params.get('ate')),
      // ordenar por nota so faz sentido com um minimo de votos
      min_votes: params.get('ordem') === 'rating' ? 100 : undefined,
      page: int(params.get('pagina')) ?? 1,
      page_size: 24,
    }),
    [params, urlQ, smart, defaultSort],
  )

  const update = (changes: Record<string, string | number | undefined>, resetPage = true) => {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(changes)) {
      if (v === undefined || v === '' || v === 0) next.delete(k)
      else next.set(k, String(v))
    }
    if (resetPage) next.delete('pagina')
    setParams(next, { replace: 'q' in changes })
  }

  // texto digitado -> URL (com atraso)
  useEffect(() => {
    if (debounced !== urlQ) update({ q: debounced })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debounced])

  // URL -> campo (ex.: botao voltar)
  useEffect(() => {
    setText((t) => (t.trim() === urlQ ? t : urlQ))
  }, [urlQ])

  useEffect(() => {
    api.genres().then(setGenres).catch(() => {})
    api.stats().then(setStats).catch(() => {})
  }, [])

  useEffect(() => {
    const ctrl = new AbortController()
    setLoading(true)
    setError(null)
    api
      .movies(query, ctrl.signal)
      .then((d) => {
        setData(d)
        setLoading(false)
      })
      .catch((e: Error) => {
        if (ctrl.signal.aborted) return
        setError(e.message)
        setLoading(false)
      })
    return () => ctrl.abort()
  }, [query, reload])

  const activeFilters = [query.genre, query.min_rating, query.year_from, query.year_to].filter(Boolean).length
  const hasSearch = !!(query.q || activeFilters)

  const goPage = (p: number) => {
    update({ pagina: p > 1 ? p : undefined }, false)
    topRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }

  return (
    <>
      {/* Hero */}
      <section className="relative overflow-hidden border-b border-ink-700/60">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(245,176,65,0.18),transparent_60%)]"
        />
        <div className="relative mx-auto max-w-4xl px-4 pb-10 pt-14 text-center sm:pt-20">
          <h1 className="text-4xl font-bold sm:text-6xl">
            Encontre o seu próximo <span className="text-gold-400">filme</span>
          </h1>
          <p className="mx-auto mt-4 max-w-xl text-ink-300">
            {stats ? `${number(stats.total_movies)} filmes` : 'Milhares de filmes'} com notas, elenco, sinopse e muito mais.
            Busque por título ou diretor.
          </p>
          <form
            role="search"
            className="relative mx-auto mt-8 max-w-2xl"
            onSubmit={(e) => {
              e.preventDefault()
              update({ q: text.trim() })
            }}
          >
            <Search className="pointer-events-none absolute left-4 top-1/2 size-5 -translate-y-1/2 text-ink-400" aria-hidden />
            <input
              type="search"
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder={smart ? 'Título, diretor ou descreva o filme: “brinquedos que falam”…' : 'Título ou diretor…'}
              aria-label="Buscar filmes"
              maxLength={100}
              className="h-14 w-full rounded-2xl border border-ink-600 bg-ink-850/90 pl-12 pr-12 text-base shadow-2xl shadow-black/40 placeholder:text-ink-400 focus:border-gold-400 focus:outline-none focus:ring-2 focus:ring-gold-400/40"
            />
            {text && (
              <button
                type="button"
                onClick={() => {
                  setText('')
                  update({ q: undefined })
                }}
                className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-ink-400 hover:bg-ink-700 hover:text-ink-100"
                aria-label="Limpar busca"
              >
                <X className="size-4" />
              </button>
            )}
          </form>

          <div className="mt-4 flex flex-wrap items-center justify-center gap-x-3 gap-y-2 text-sm">
            <button
              type="button"
              role="switch"
              aria-checked={smart}
              onClick={() => update({ exato: smart ? 1 : undefined, ordem: undefined })}
              className="inline-flex cursor-pointer items-center gap-2 rounded-full border border-ink-600 bg-ink-850/80 py-1 pl-1 pr-3 text-ink-300 hover:border-ink-400"
              title="A busca inteligente entende gêneros e descrições, não só o título"
            >
              <span className={`relative h-5 w-9 rounded-full transition ${smart ? 'bg-gold-400' : 'bg-ink-600'}`}>
                <span className={`absolute top-0.5 size-4 rounded-full bg-ink-950 transition-all ${smart ? 'left-[18px]' : 'left-0.5'}`} />
              </span>
              <Sparkles className={`size-3.5 ${smart ? 'text-gold-400' : ''}`} aria-hidden />
              Busca inteligente
            </button>
            {smart && !text && (
              <>
                <span className="text-ink-400">Experimente:</span>
                {EXAMPLES.slice(0, 4).map((ex) => (
                  <button
                    key={ex}
                    type="button"
                    onClick={() => {
                      setText(ex)
                      update({ q: ex })
                    }}
                    className="cursor-pointer text-gold-300/90 underline decoration-gold-400/30 underline-offset-4 hover:text-gold-300 hover:decoration-gold-300"
                  >
                    {ex}
                  </button>
                ))}
              </>
            )}
          </div>
        </div>

        {/* Generos */}
        {genres.length > 0 && (
          <div className="scrollbar-none relative mx-auto flex max-w-7xl gap-2 overflow-x-auto px-4 pb-6 sm:flex-wrap sm:justify-center sm:px-6">
            <GenreChip active={!query.genre} onClick={() => update({ genero: undefined })}>
              Todos
            </GenreChip>
            {genres.map((g) => (
              <GenreChip key={g} active={query.genre === g} onClick={() => update({ genero: query.genre === g ? undefined : g })}>
                {genreLabel(g)}
              </GenreChip>
            ))}
          </div>
        )}
      </section>

      <div ref={topRef} className="mx-auto max-w-7xl scroll-mt-16 px-4 py-8 sm:px-6">
        {/* Barra de resultados */}
        <div className="mb-6 flex flex-wrap items-center gap-3">
          <p className="mr-auto text-sm text-ink-300" aria-live="polite">
            {data && !loading ? (
              <>
                <strong className="text-ink-100">{number(data.total)}</strong> {data.total === 1 ? 'filme' : 'filmes'}
                {query.q && (
                  <>
                    {' '}
                    para <strong className="text-gold-300">“{query.q}”</strong>
                  </>
                )}
              </>
            ) : (
              'Buscando…'
            )}
          </p>

          <label className="flex items-center gap-2 text-sm text-ink-300">
            <span className="hidden sm:inline">Ordenar por</span>
            <select
              className="input w-auto py-1.5"
              value={query.sort}
              onChange={(e) => update({ ordem: e.target.value === defaultSort ? undefined : e.target.value })}
            >
              {SORTS.filter((s) => s.value !== 'relevance' || (urlQ && smart)).map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </label>
          <button
            className="btn-ghost px-2.5"
            onClick={() => update({ dir: query.order === 'desc' ? 'asc' : undefined })}
            title={query.order === 'desc' ? 'Decrescente' : 'Crescente'}
            aria-label={`Ordem ${query.order === 'desc' ? 'decrescente' : 'crescente'}. Clique para inverter.`}
          >
            {query.order === 'desc' ? <ArrowDownWideNarrow className="size-4" /> : <ArrowUpNarrowWide className="size-4" />}
          </button>
          <button
            className={`btn-ghost ${showFilters || activeFilters ? 'border-gold-400/60 text-gold-300' : ''}`}
            onClick={() => setShowFilters((s) => !s)}
            aria-expanded={showFilters}
          >
            <SlidersHorizontal className="size-4" aria-hidden />
            Filtros{activeFilters ? ` (${activeFilters})` : ''}
          </button>
        </div>

        <AnimatePresence initial={false}>
          {showFilters && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              className="overflow-hidden"
            >
              <div className="card mb-6 grid gap-5 p-5 sm:grid-cols-[1fr_auto_auto]">
                <div>
                  <span className="label">Nota mínima</span>
                  <div className="flex flex-wrap gap-1.5">
                    {RATINGS.map((r) => (
                      <button
                        key={r}
                        onClick={() => update({ nota: r || undefined })}
                        className={`btn px-3 py-1.5 ${
                          (query.min_rating ?? 0) === r ? 'bg-gold-400 text-ink-950' : 'bg-ink-800 text-ink-300 hover:bg-ink-700'
                        }`}
                      >
                        {r ? `${r}+` : 'Qualquer'}
                      </button>
                    ))}
                  </div>
                </div>
                <YearInput label="Ano (de)" value={query.year_from} onChange={(v) => update({ de: v })} />
                <YearInput label="Ano (até)" value={query.year_to} onChange={(v) => update({ ate: v })} />
                {hasSearch && (
                  <button
                    className="text-left text-xs text-ink-400 underline underline-offset-2 hover:text-ink-100 sm:col-span-3"
                    onClick={() => {
                      setText('')
                      setParams(new URLSearchParams())
                    }}
                  >
                    Limpar busca e filtros
                  </button>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {data?.interpretation && query.q && !loading && <InterpretationNote it={data.interpretation} />}

        {error ? (
          <ErrorBox onRetry={() => setReload((r) => r + 1)}>{error}</ErrorBox>
        ) : loading && !data ? (
          <Grid>
            {Array.from({ length: 12 }, (_, i) => (
              <MovieCardSkeleton key={i} />
            ))}
          </Grid>
        ) : data && data.items.length === 0 ? (
          <Empty title="Nenhum filme encontrado">
            Tente outro termo ou remova alguns filtros.
          </Empty>
        ) : data ? (
          <div className={loading ? 'opacity-50 transition-opacity' : 'transition-opacity'}>
            <Grid>
              {data.items.map((m, i) => (
                <MovieCard key={m.id} movie={m} index={i} />
              ))}
            </Grid>
            <div className="mt-10">
              <Pagination page={data.page} pages={data.pages} onChange={goPage} />
            </div>
          </div>
        ) : null}
      </div>
    </>
  )
}

function Grid({ children }: { children: ReactNode }) {
  return <div className="grid grid-cols-2 gap-x-4 gap-y-7 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6">{children}</div>
}

function GenreChip({ active, onClick, children }: { active: boolean; onClick: () => void; children: ReactNode }) {
  return (
    <button
      onClick={onClick}
      aria-pressed={active}
      className={`shrink-0 cursor-pointer rounded-full border px-3.5 py-1.5 text-sm transition ${
        active
          ? 'border-gold-400 bg-gold-400 font-semibold text-ink-950'
          : 'border-ink-600 bg-ink-850 text-ink-300 hover:border-ink-400 hover:text-ink-100'
      }`}
    >
      {children}
    </button>
  )
}

function YearInput({ label, value, onChange }: { label: string; value?: number; onChange: (v?: number) => void }) {
  const [v, setV] = useState(value ? String(value) : '')
  useEffect(() => setV(value ? String(value) : ''), [value])
  const commit = () => {
    const n = parseInt(v, 10)
    onChange(n >= 1800 && n <= 2100 ? n : undefined)
  }
  return (
    <label>
      <span className="label">{label}</span>
      <input
        className="input w-28"
        inputMode="numeric"
        placeholder="AAAA"
        maxLength={4}
        value={v}
        onChange={(e) => setV(e.target.value.replace(/\D/g, ''))}
        onBlur={commit}
        onKeyDown={(e) => e.key === 'Enter' && commit()}
      />
    </label>
  )
}

function periodLabel(from: number | null, to: number | null) {
  if (from && to) return from === to ? `de ${from}` : `de ${from} a ${to}`
  if (from) return `de ${from} em diante`
  if (to) return `até ${to}`
  return ''
}

function InterpretationNote({ it }: { it: Interpretation }) {
  const genres = it.genres.map(genreLabel).join(' + ')
  const period = periodLabel(it.year_from, it.year_to)
  const periodNote = period && (
    <>
      , <strong className="text-gold-300">{period}</strong>
    </>
  )
  let msg: ReactNode
  if (it.mode === 'genre') {
    msg = (
      <>
        Entendi: {it.best ? 'os mais bem avaliados de ' : 'filmes de '}
        <strong className="text-gold-300">{genres || 'todos os gêneros'}</strong>
        {periodNote}
        {it.best ? '.' : ', dos mais populares para os menos.'}
      </>
    )
  } else if (it.mode === 'smart') {
    msg = (
      <>
        Resultados pelo título e pelo <strong className="text-gold-300">significado</strong> da sua frase
        {genres && (
          <>
            , priorizando <strong className="text-gold-300">{genres}</strong>
          </>
        )}
        {periodNote}
        .
      </>
    )
  } else if (!it.semantic_ready) {
    msg = 'A busca por descrição ainda está sendo preparada no servidor. Por enquanto, mostrando resultados só pelo título.'
  } else {
    return null
  }
  return (
    <p className="mb-5 flex items-start gap-2 rounded-xl border border-gold-400/20 bg-gold-400/5 px-4 py-2.5 text-sm text-ink-300">
      <Sparkles className="mt-0.5 size-4 shrink-0 text-gold-400" aria-hidden />
      <span>{msg}</span>
    </p>
  )
}
