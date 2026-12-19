// Cliente da API. A sessao fica num cookie HttpOnly (o JavaScript nunca ve o token).
// Toda requisicao que altera dados envia X-Requested-With, exigido pelo backend (anti-CSRF).

export interface MovieCard {
  id: number
  title: string
  title_pt: string | null
  release_date: string | null
  genres: string[]
  vote_average: number | null
  vote_count: number | null
  popularity: number | null
  poster_url: string | null
  backdrop_url: string | null
}

export interface CastMember {
  name: string
  character: string | null
}

export interface MovieDetail extends MovieCard {
  original_title: string | null
  overview: string | null
  overview_pt: string | null
  tagline: string | null
  runtime: number | null
  keywords: string[]
  original_language: string | null
  homepage: string | null
  budget: number | null
  revenue: number | null
  director: string | null
  cast: CastMember[]
  tmdb_synced_at: string | null
  updated_at: string
}

export interface Interpretation {
  /** genre: virou filtro de genero; smart: titulo + significado; text: so titulo */
  mode: 'genre' | 'smart' | 'text'
  genres: string[]
  best: boolean
  semantic_ready: boolean
  /** periodo entendido na frase ("antes de 2000" -> year_to 1999) */
  year_from: number | null
  year_to: number | null
}

export interface MoviePage {
  items: MovieCard[]
  total: number
  page: number
  page_size: number
  pages: number
  interpretation: Interpretation | null
}

export interface MovieInput {
  id?: number | null
  title: string
  title_pt: string | null
  original_title: string | null
  overview: string | null
  overview_pt: string | null
  tagline: string | null
  release_date: string | null
  runtime: number | null
  genres: string[]
  original_language: string | null
  homepage: string | null
  budget: number | null
  revenue: number | null
  director: string | null
  vote_average: number | null
  vote_count: number | null
}

export interface User {
  id: number
  username: string
  is_admin: boolean
  last_login: string | null
}

export interface Stats {
  total_movies: number
  with_poster: number
  synced: number
  avg_rating: number | null
  genres: { name: string; count: number }[]
  tmdb_configured: boolean
  semantic: SemanticStatus
}

export interface SemanticStatus {
  enabled: boolean
  ready: boolean
  building: boolean
  indexed: number
  total: number
  message: string
  error: string | null
}

export interface SyncState {
  running: boolean
  done: number
  total: number
  errors: number
  message: string
  finished_at: string | null
}

export interface AuditEntry {
  id: number
  username: string
  action: string
  movie_id: number | null
  details: Record<string, unknown>
  ip: string | null
  created_at: string
}

export type SortKey = 'relevance' | 'popularity' | 'rating' | 'votes' | 'year' | 'title'

export interface MovieQuery {
  q?: string
  smart?: boolean
  genre?: string
  sort?: SortKey
  order?: 'asc' | 'desc'
  min_rating?: number
  min_votes?: number
  year_from?: number
  year_to?: number
  page?: number
  page_size?: number
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

function errorMessage(body: unknown, status: number): string {
  if (body && typeof body === 'object' && 'detail' in body) {
    const d = (body as { detail: unknown }).detail
    if (typeof d === 'string') return d
    if (Array.isArray(d)) {
      // erros de validacao do FastAPI/Pydantic
      return d
        .map((e: { loc?: unknown[]; msg?: string }) => {
          const field = e.loc?.filter((x) => x !== 'body').join('.')
          return field ? `${field}: ${e.msg}` : e.msg
        })
        .join('; ')
    }
  }
  if (status === 0) return 'Não foi possível conectar ao servidor.'
  return `Erro ${status}`
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  headers.set('X-Requested-With', 'busca-filme')
  if (init.body && !(init.body instanceof FormData)) headers.set('Content-Type', 'application/json')

  let res: Response
  try {
    res = await fetch(path, { ...init, headers, credentials: 'same-origin' })
  } catch {
    throw new ApiError(0, errorMessage(null, 0))
  }
  if (res.status === 204) return undefined as T
  const body = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, errorMessage(body, res.status))
  return body as T
}

function qs(params: object): string {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '' && v !== 0 && v !== true) sp.set(k, String(v))
  }
  const s = sp.toString()
  return s ? `?${s}` : ''
}

const json = (data: unknown) => JSON.stringify(data)

export const api = {
  movies: (query: MovieQuery, signal?: AbortSignal) => request<MoviePage>(`/api/movies${qs(query)}`, { signal }),
  movie: (id: number, signal?: AbortSignal) => request<MovieDetail>(`/api/movies/${id}`, { signal }),
  similar: (id: number, signal?: AbortSignal) => request<MovieCard[]>(`/api/movies/${id}/similar?limit=12`, { signal }),
  genres: () => request<string[]>('/api/genres'),
  stats: () => request<Stats>('/api/stats'),

  me: () => request<User>('/api/auth/me'),
  login: (username: string, password: string) =>
    request<User>('/api/auth/login', { method: 'POST', body: json({ username, password }) }),
  logout: () => request<void>('/api/auth/logout', { method: 'POST' }),
  changePassword: (current_password: string, new_password: string) =>
    request<void>('/api/auth/change-password', { method: 'POST', body: json({ current_password, new_password }) }),

  createMovie: (data: MovieInput) => request<MovieDetail>('/api/admin/movies', { method: 'POST', body: json(data) }),
  updateMovie: (id: number, data: MovieInput) =>
    request<MovieDetail>(`/api/admin/movies/${id}`, { method: 'PUT', body: json(data) }),
  deleteMovie: (id: number) => request<void>(`/api/admin/movies/${id}`, { method: 'DELETE' }),
  syncMovie: (id: number) => request<MovieDetail>(`/api/admin/movies/${id}/sync`, { method: 'POST' }),
  uploadPoster: (id: number, file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return request<MovieDetail>(`/api/admin/movies/${id}/poster`, { method: 'POST', body: fd })
  },
  startSync: (onlyMissing: boolean) =>
    request<SyncState>(`/api/admin/sync?only_missing=${onlyMissing}`, { method: 'POST' }),
  syncStatus: () => request<SyncState>('/api/admin/sync'),
  semanticRebuild: () => request<SemanticStatus>('/api/admin/semantic/rebuild', { method: 'POST' }),
  audit: (limit = 50) => request<AuditEntry[]>(`/api/admin/audit?limit=${limit}`),
}
