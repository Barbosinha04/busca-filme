import { ArrowLeft, Check, Eye, RefreshCw, Save, Trash2, Upload } from 'lucide-react'
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { ErrorBox, PageLoader, Poster, Spinner } from '../../components/ui'
import { api, type MovieDetail, type MovieInput } from '../../lib/api'
import { dateTime, GENRE_PT, genreLabel } from '../../lib/format'
import { useTitle } from '../../lib/hooks'

type Form = Record<keyof Omit<MovieInput, 'genres' | 'id'>, string> & { genres: string[]; id: string }

const EMPTY: Form = {
  id: '',
  title: '',
  title_pt: '',
  original_title: '',
  overview: '',
  overview_pt: '',
  tagline: '',
  release_date: '',
  runtime: '',
  genres: [],
  original_language: '',
  homepage: '',
  budget: '',
  revenue: '',
  director: '',
  vote_average: '',
  vote_count: '',
}

function toForm(m: MovieDetail): Form {
  const s = (v: string | number | null) => (v == null ? '' : String(v))
  return {
    id: String(m.id),
    title: m.title,
    title_pt: s(m.title_pt),
    original_title: s(m.original_title),
    overview: s(m.overview),
    overview_pt: s(m.overview_pt),
    tagline: s(m.tagline),
    release_date: s(m.release_date),
    runtime: s(m.runtime),
    genres: m.genres,
    original_language: s(m.original_language),
    homepage: s(m.homepage),
    budget: s(m.budget),
    revenue: s(m.revenue),
    director: s(m.director),
    vote_average: s(m.vote_average),
    vote_count: s(m.vote_count),
  }
}

function toInput(f: Form, isNew: boolean): MovieInput {
  const str = (v: string) => (v.trim() ? v.trim() : null)
  const int = (v: string) => (v.trim() ? parseInt(v, 10) : null)
  const flt = (v: string) => (v.trim() ? parseFloat(v.replace(',', '.')) : null)
  const data: MovieInput = {
    title: f.title.trim(),
    title_pt: str(f.title_pt),
    original_title: str(f.original_title),
    overview: str(f.overview),
    overview_pt: str(f.overview_pt),
    tagline: str(f.tagline),
    release_date: str(f.release_date),
    runtime: int(f.runtime),
    genres: f.genres,
    original_language: str(f.original_language),
    homepage: str(f.homepage),
    budget: int(f.budget),
    revenue: int(f.revenue),
    director: str(f.director),
    vote_average: flt(f.vote_average),
    vote_count: int(f.vote_count),
  }
  if (isNew) data.id = int(f.id)
  return data
}

export default function MovieForm() {
  const { id } = useParams()
  const isNew = !id
  const navigate = useNavigate()
  const [movie, setMovie] = useState<MovieDetail | null>(null)
  const [form, setForm] = useState<Form>(EMPTY)
  const [error, setError] = useState<string | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [busy, setBusy] = useState<null | 'save' | 'sync' | 'poster' | 'delete'>(null)
  const [saved, setSaved] = useState(false)
  const [newGenre, setNewGenre] = useState('')
  const fileRef = useRef<HTMLInputElement>(null)

  useTitle(isNew ? 'Novo filme' : movie ? `Editar ${movie.title}` : 'Editar filme')

  useEffect(() => {
    if (isNew) {
      setMovie(null)
      setForm(EMPTY)
      return
    }
    api
      .movie(Number(id))
      .then((m) => {
        setMovie(m)
        setForm(toForm(m))
      })
      .catch((e: Error) => setLoadError(e.message))
  }, [id, isNew])

  const set = (k: keyof Form) => (e: { target: { value: string } }) => {
    setSaved(false)
    setForm((f) => ({ ...f, [k]: e.target.value }))
  }

  const toggleGenre = (g: string) => {
    setSaved(false)
    setForm((f) => ({ ...f, genres: f.genres.includes(g) ? f.genres.filter((x) => x !== g) : [...f.genres, g] }))
  }

  const run = async (kind: NonNullable<typeof busy>, fn: () => Promise<void>) => {
    setBusy(kind)
    setError(null)
    try {
      await fn()
    } catch (e) {
      setError((e as Error).message)
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } finally {
      setBusy(null)
    }
  }

  const save = () =>
    run('save', async () => {
      const data = toInput(form, isNew)
      if (isNew) {
        const m = await api.createMovie(data)
        navigate(`/admin/filmes/${m.id}`, { replace: true })
      } else {
        const m = await api.updateMovie(Number(id), data)
        setMovie(m)
        setForm(toForm(m))
        setSaved(true)
      }
    })

  const refreshFrom = (m: MovieDetail) => {
    setMovie(m)
    setForm(toForm(m))
  }

  if (loadError) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-16">
        <ErrorBox>{loadError}</ErrorBox>
      </div>
    )
  }
  if (!isNew && !movie) return <PageLoader />

  const knownGenres = Array.from(new Set([...Object.keys(GENRE_PT), ...form.genres]))

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6">
      <Link to="/admin" className="btn -ml-3 px-3 text-ink-300 hover:text-ink-100">
        <ArrowLeft className="size-4" aria-hidden /> Administração
      </Link>
      <div className="mt-2 flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-3xl font-bold">{isNew ? 'Novo filme' : 'Editar filme'}</h1>
        {movie && (
          <Link to={`/filme/${movie.id}`} className="btn-ghost">
            <Eye className="size-4" aria-hidden /> Ver no site
          </Link>
        )}
      </div>

      {error && (
        <div className="mt-6">
          <ErrorBox>{error}</ErrorBox>
        </div>
      )}

      <form
        className="mt-6 grid gap-6 lg:grid-cols-[220px_1fr]"
        onSubmit={(e) => {
          e.preventDefault()
          void save()
        }}
      >
        {/* Coluna da imagem */}
        <aside className="space-y-3">
          <Poster src={movie?.poster_url ?? null} alt={form.title || 'Pôster'} className="aspect-[2/3] w-full rounded-xl border border-ink-700" />
          {movie ? (
            <>
              <input
                ref={fileRef}
                type="file"
                accept="image/jpeg,image/png,image/webp"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0]
                  e.target.value = ''
                  if (file) void run('poster', async () => refreshFrom(await api.uploadPoster(movie.id, file)))
                }}
              />
              <button type="button" className="btn-ghost w-full" disabled={!!busy} onClick={() => fileRef.current?.click()}>
                {busy === 'poster' ? <Spinner className="size-4" /> : <Upload className="size-4" aria-hidden />} Enviar pôster
              </button>
              <p className="text-xs text-ink-400">JPG, PNG ou WEBP, até 5 MB.</p>
              <button
                type="button"
                className="btn-ghost w-full"
                disabled={!!busy}
                onClick={() => run('sync', async () => refreshFrom(await api.syncMovie(movie.id)))}
              >
                {busy === 'sync' ? <Spinner className="size-4" /> : <RefreshCw className="size-4" aria-hidden />} Sincronizar TMDB
              </button>
              <p className="text-xs text-ink-400">
                Última sincronização: {dateTime(movie.tmdb_synced_at)}
                <br />
                Atualizado em: {dateTime(movie.updated_at)}
              </p>
            </>
          ) : (
            <p className="text-xs text-ink-400">Salve o filme para poder enviar um pôster ou sincronizar com o TMDB.</p>
          )}
        </aside>

        <div className="space-y-6">
          <Fieldset title="Identificação">
            {isNew && (
              <Field label="ID do TMDB (opcional)" hint="Informe para poder sincronizar imagem e nota.">
                <input className="input" inputMode="numeric" value={form.id} onChange={(e) => set('id')({ target: { value: e.target.value.replace(/\D/g, '') } })} />
              </Field>
            )}
            <Field label="Título *">
              <input className="input" required maxLength={300} value={form.title} onChange={set('title')} />
            </Field>
            <Field label="Título em português">
              <input className="input" maxLength={300} value={form.title_pt} onChange={set('title_pt')} />
            </Field>
            <Field label="Título original">
              <input className="input" maxLength={300} value={form.original_title} onChange={set('original_title')} />
            </Field>
            <Field label="Frase de efeito (tagline)">
              <input className="input" maxLength={500} value={form.tagline} onChange={set('tagline')} />
            </Field>
          </Fieldset>

          <Fieldset title="Sinopse">
            <Field label="Sinopse em português" wide>
              <textarea className="input min-h-28" maxLength={5000} value={form.overview_pt} onChange={set('overview_pt')} />
            </Field>
            <Field label="Sinopse original (inglês)" wide>
              <textarea className="input min-h-28" maxLength={5000} value={form.overview} onChange={set('overview')} />
            </Field>
          </Fieldset>

          <Fieldset title="Detalhes">
            <Field label="Lançamento">
              <input className="input" type="date" value={form.release_date} onChange={set('release_date')} />
            </Field>
            <Field label="Duração (min)">
              <input className="input" type="number" min={0} max={1000} value={form.runtime} onChange={set('runtime')} />
            </Field>
            <Field label="Direção">
              <input className="input" maxLength={200} value={form.director} onChange={set('director')} />
            </Field>
            <Field label="Idioma original (código)" hint="Ex.: en, pt, fr">
              <input className="input" maxLength={10} value={form.original_language} onChange={set('original_language')} />
            </Field>
            <Field label="Site oficial" wide>
              <input className="input" type="url" placeholder="https://" maxLength={500} value={form.homepage} onChange={set('homepage')} />
            </Field>
            <Field label="Orçamento (US$)">
              <input className="input" type="number" min={0} value={form.budget} onChange={set('budget')} />
            </Field>
            <Field label="Bilheteria (US$)">
              <input className="input" type="number" min={0} value={form.revenue} onChange={set('revenue')} />
            </Field>
            <Field label="Nota (0 a 10)">
              <input className="input" type="number" min={0} max={10} step={0.1} value={form.vote_average} onChange={set('vote_average')} />
            </Field>
            <Field label="Nº de votos">
              <input className="input" type="number" min={0} value={form.vote_count} onChange={set('vote_count')} />
            </Field>
          </Fieldset>

          <Fieldset title="Gêneros">
            <div className="flex flex-wrap gap-2 sm:col-span-2">
              {knownGenres.map((g) => {
                const on = form.genres.includes(g)
                return (
                  <button
                    key={g}
                    type="button"
                    aria-pressed={on}
                    onClick={() => toggleGenre(g)}
                    className={`cursor-pointer rounded-full border px-3 py-1 text-sm ${
                      on ? 'border-gold-400 bg-gold-400 font-semibold text-ink-950' : 'border-ink-600 text-ink-300 hover:border-ink-400'
                    }`}
                  >
                    {on && <Check className="-ml-0.5 mr-1 inline size-3.5" aria-hidden />}
                    {genreLabel(g)}
                  </button>
                )
              })}
            </div>
            <div className="flex gap-2 sm:col-span-2">
              <input
                className="input max-w-xs"
                placeholder="Outro gênero"
                maxLength={50}
                value={newGenre}
                onChange={(e) => setNewGenre(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault()
                    const g = newGenre.trim()
                    if (g && !form.genres.includes(g)) toggleGenre(g)
                    setNewGenre('')
                  }
                }}
              />
            </div>
          </Fieldset>

          <div className="sticky bottom-0 -mx-4 flex flex-wrap items-center gap-3 border-t border-ink-700 bg-ink-900/90 px-4 py-4 backdrop-blur sm:mx-0 sm:rounded-xl sm:border">
            <button type="submit" className="btn-primary" disabled={!!busy}>
              {busy === 'save' ? <Spinner className="size-4" /> : <Save className="size-4" aria-hidden />}
              {isNew ? 'Cadastrar filme' : 'Salvar alterações'}
            </button>
            {saved && (
              <span className="inline-flex items-center gap-1 text-sm text-emerald-400" role="status">
                <Check className="size-4" aria-hidden /> Salvo
              </span>
            )}
            {movie && (
              <button
                type="button"
                className="btn-danger ml-auto"
                disabled={!!busy}
                onClick={() => {
                  if (!confirm(`Excluir "${movie.title}"? Essa ação não pode ser desfeita.`)) return
                  void run('delete', async () => {
                    await api.deleteMovie(movie.id)
                    navigate('/admin', { replace: true })
                  })
                }}
              >
                <Trash2 className="size-4" aria-hidden /> Excluir
              </button>
            )}
          </div>
        </div>
      </form>
    </div>
  )
}

function Fieldset({ title, children }: { title: string; children: ReactNode }) {
  return (
    <fieldset className="card grid gap-4 p-5 sm:grid-cols-2">
      <legend className="sr-only">{title}</legend>
      <h2 className="text-base font-semibold sm:col-span-2">{title}</h2>
      {children}
    </fieldset>
  )
}

function Field({ label, hint, wide, children }: { label: string; hint?: string; wide?: boolean; children: ReactNode }) {
  return (
    <label className={`block ${wide ? 'sm:col-span-2' : ''}`}>
      <span className="label">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-ink-400">{hint}</span>}
    </label>
  )
}
