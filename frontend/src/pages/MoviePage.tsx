import { ArrowLeft, Calendar, Clock, ExternalLink, Globe, Pencil, User as UserIcon } from 'lucide-react'
import { motion } from 'motion/react'
import { useEffect, useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { MovieCard } from '../components/MovieCard'
import { Empty, ErrorBox, PageLoader, Poster, Rating } from '../components/ui'
import { api, ApiError, type MovieCard as Card, type MovieDetail } from '../lib/api'
import { useAuth } from '../lib/auth'
import { dateLong, displayTitle, genreLabel, language, money, number, runtime, year } from '../lib/format'
import { useTitle } from '../lib/hooks'

export default function MoviePage() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const [movie, setMovie] = useState<MovieDetail | null>(null)
  const [error, setError] = useState<{ status: number; message: string } | null>(null)
  const [reload, setReload] = useState(0)
  const [similar, setSimilar] = useState<{ id: number; items: Card[] } | null>(null)
  const movieId = Number(id)

  useEffect(() => {
    if (!Number.isInteger(movieId) || movieId < 1) return
    const ctrl = new AbortController()
    api
      .similar(movieId, ctrl.signal)
      .then((items) => setSimilar({ id: movieId, items }))
      .catch(() => {})
    return () => ctrl.abort()
  }, [movieId])

  useTitle(movie ? displayTitle(movie) : null)

  useEffect(() => {
    if (!Number.isInteger(movieId) || movieId < 1) {
      setError({ status: 404, message: 'Filme não encontrado.' })
      return
    }
    const ctrl = new AbortController()
    setError(null)
    api
      .movie(movieId, ctrl.signal)
      .then(setMovie)
      .catch((e: Error) => {
        if (!ctrl.signal.aborted) setError({ status: e instanceof ApiError ? e.status : 0, message: e.message })
      })
    window.scrollTo({ top: 0 })
    return () => ctrl.abort()
  }, [movieId, reload])

  if (error) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16">
        {error.status === 404 ? (
          <Empty title="Filme não encontrado">
            <Link to="/" className="text-gold-300 underline">
              Voltar para a busca
            </Link>
          </Empty>
        ) : (
          <ErrorBox onRetry={() => setReload((r) => r + 1)}>{error.message}</ErrorBox>
        )}
      </div>
    )
  }
  if (!movie || movie.id !== movieId) return <PageLoader />

  const title = displayTitle(movie)
  const overview = movie.overview_pt || movie.overview
  const showOriginal = movie.original_title && movie.original_title !== title

  return (
    <article>
      {/* Fundo */}
      <div className="relative">
        <div className="absolute inset-0 -z-10 h-[520px] overflow-hidden" aria-hidden>
          {movie.backdrop_url && (
            <img src={movie.backdrop_url} alt="" className="size-full object-cover object-top opacity-35" />
          )}
          <div className="absolute inset-0 bg-gradient-to-b from-ink-900/30 via-ink-900/80 to-ink-900" />
          <div className="absolute inset-0 bg-gradient-to-r from-ink-900/90 to-transparent" />
        </div>

        <div className="mx-auto max-w-6xl px-4 pb-10 pt-6 sm:px-6">
          <button
            onClick={() => (window.history.length > 1 ? navigate(-1) : navigate('/'))}
            className="btn -ml-3 px-3 text-ink-300 hover:text-ink-100"
          >
            <ArrowLeft className="size-4" aria-hidden /> Voltar
          </button>

          <div className="mt-4 grid gap-8 md:grid-cols-[280px_1fr] lg:gap-12">
            <motion.div initial={{ opacity: 0, scale: 0.96 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.35 }}>
              <Poster
                src={movie.poster_url}
                alt={`Pôster de ${title}`}
                className="mx-auto aspect-[2/3] w-56 rounded-2xl border border-ink-700 shadow-2xl shadow-black/60 md:w-full"
              />
            </motion.div>

            <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.35, delay: 0.05 }}>
              <div className="flex flex-wrap items-start gap-3">
                <h1 className="flex-1 text-3xl font-bold sm:text-5xl">
                  {title}
                  {year(movie.release_date) && (
                    <span className="ml-3 font-normal text-ink-400">({year(movie.release_date)})</span>
                  )}
                </h1>
                {user?.is_admin && (
                  <Link to={`/admin/filmes/${movie.id}`} className="btn-ghost">
                    <Pencil className="size-4" aria-hidden /> Editar
                  </Link>
                )}
              </div>
              {showOriginal && <p className="mt-1 text-ink-400">Título original: {movie.original_title}</p>}
              {movie.tagline && <p className="mt-3 text-lg italic text-gold-300/90">“{movie.tagline}”</p>}

              <div className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3">
                <div className="flex items-center gap-3">
                  <Rating value={movie.vote_average} count={movie.vote_count} size="lg" />
                  {!!movie.vote_count && <span className="text-sm text-ink-400">{number(movie.vote_count)} votos</span>}
                </div>
                <Meta icon={<Calendar className="size-4" />}>{dateLong(movie.release_date)}</Meta>
                <Meta icon={<Clock className="size-4" />}>{runtime(movie.runtime)}</Meta>
                <Meta icon={<Globe className="size-4" />}>{language(movie.original_language)}</Meta>
              </div>

              {movie.genres.length > 0 && (
                <ul className="mt-5 flex flex-wrap gap-2" aria-label="Gêneros">
                  {movie.genres.map((g) => (
                    <li key={g}>
                      <Link
                        to={`/?genero=${encodeURIComponent(g)}`}
                        className="rounded-full border border-ink-600 bg-ink-850/70 px-3 py-1 text-sm text-ink-300 hover:border-gold-400 hover:text-gold-300"
                      >
                        {genreLabel(g)}
                      </Link>
                    </li>
                  ))}
                </ul>
              )}

              <section className="mt-8">
                <h2 className="text-xl font-semibold">Sinopse</h2>
                <p className="mt-2 max-w-3xl leading-relaxed text-ink-300">{overview || 'Sinopse não disponível.'}</p>
              </section>

              {movie.director && (
                <p className="mt-6 text-sm">
                  <span className="text-ink-400">Direção: </span>
                  <Link to={`/?q=${encodeURIComponent(movie.director)}`} className="font-semibold hover:text-gold-300">
                    {movie.director}
                  </Link>
                </p>
              )}

              {movie.homepage && /^https?:\/\//i.test(movie.homepage) && (
                <a
                  href={movie.homepage}
                  target="_blank"
                  rel="noreferrer noopener"
                  className="mt-6 inline-flex items-center gap-1.5 text-sm text-gold-300 hover:underline"
                >
                  Site oficial <ExternalLink className="size-3.5" aria-hidden />
                </a>
              )}
            </motion.div>
          </div>
        </div>
      </div>

      <div className="mx-auto max-w-6xl space-y-12 px-4 pb-16 sm:px-6">
        {movie.cast.length > 0 && (
          <section>
            <h2 className="mb-4 text-xl font-semibold">Elenco principal</h2>
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
              {movie.cast.map((c, i) => (
                <li key={`${c.name}-${i}`} className="card flex items-center gap-3 p-3">
                  <span className="grid size-10 shrink-0 place-items-center rounded-full bg-ink-700 text-sm font-semibold text-gold-300">
                    {initials(c.name) || <UserIcon className="size-4" />}
                  </span>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-semibold">{c.name}</p>
                    {c.character && <p className="truncate text-xs text-ink-400">{c.character}</p>}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        )}

        <section>
          <h2 className="mb-4 text-xl font-semibold">Ficha técnica</h2>
          <dl className="grid gap-px overflow-hidden rounded-2xl border border-ink-700 bg-ink-700 sm:grid-cols-2 lg:grid-cols-4">
            <Fact label="Orçamento" value={money(movie.budget)} />
            <Fact label="Bilheteria" value={money(movie.revenue)} />
            <Fact label="Duração" value={runtime(movie.runtime)} />
            <Fact label="Idioma original" value={language(movie.original_language)} />
          </dl>
        </section>

        {similar?.id === movie.id && similar.items.length > 0 && (
          <section>
            <h2 className="mb-1 text-xl font-semibold">Filmes parecidos</h2>
            <p className="mb-4 text-sm text-ink-400">Com história, tema e gêneros semelhantes.</p>
            <div className="grid grid-cols-2 gap-x-4 gap-y-7 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6">
              {similar.items.map((m, i) => (
                <MovieCard key={m.id} movie={m} index={i} />
              ))}
            </div>
          </section>
        )}

        {movie.keywords.length > 0 && (
          <section>
            <h2 className="mb-3 text-xl font-semibold">Palavras-chave</h2>
            <ul className="flex flex-wrap gap-2">
              {movie.keywords.map((k) => (
                <li key={k} className="rounded-md bg-ink-800 px-2.5 py-1 text-xs text-ink-300">
                  {k}
                </li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </article>
  )
}

function initials(name: string) {
  const p = name.trim().split(/\s+/)
  return ((p[0]?.[0] ?? '') + (p.length > 1 ? p[p.length - 1][0] : '')).toUpperCase()
}

function Meta({ icon, children }: { icon: ReactNode; children: ReactNode }) {
  if (!children) return null
  return (
    <span className="inline-flex items-center gap-1.5 text-sm text-ink-300">
      <span className="text-ink-400" aria-hidden>
        {icon}
      </span>
      {children}
    </span>
  )
}

function Fact({ label, value }: { label: string; value: string | null }) {
  return (
    <div className="bg-ink-850 p-4">
      <dt className="text-xs uppercase tracking-wider text-ink-400">{label}</dt>
      <dd className="mt-1 font-semibold">{value ?? '—'}</dd>
    </div>
  )
}
