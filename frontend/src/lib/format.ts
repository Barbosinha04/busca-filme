export const GENRE_PT: Record<string, string> = {
  Action: 'Ação',
  Adventure: 'Aventura',
  Animation: 'Animação',
  Comedy: 'Comédia',
  Crime: 'Crime',
  Documentary: 'Documentário',
  Drama: 'Drama',
  Family: 'Família',
  Fantasy: 'Fantasia',
  Foreign: 'Estrangeiro',
  History: 'História',
  Horror: 'Terror',
  Music: 'Música',
  Mystery: 'Mistério',
  Romance: 'Romance',
  'Science Fiction': 'Ficção científica',
  'TV Movie': 'Filme para TV',
  Thriller: 'Suspense',
  War: 'Guerra',
  Western: 'Faroeste',
}

export const genreLabel = (g: string) => GENRE_PT[g] ?? g

export const year = (d: string | null) => (d ? d.slice(0, 4) : null)

export const displayTitle = (m: { title: string; title_pt: string | null }) => m.title_pt || m.title

export function runtime(min: number | null) {
  if (!min) return null
  const h = Math.floor(min / 60)
  const m = min % 60
  return h ? `${h}h ${m.toString().padStart(2, '0')}min` : `${m}min`
}

const usd = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'USD', maximumFractionDigits: 0 })
export const money = (v: number | null) => (v ? usd.format(v) : null)

const num = new Intl.NumberFormat('pt-BR')
export const number = (v: number | null | undefined) => (v == null ? '-' : num.format(v))

const dt = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
export const dateTime = (v: string | null) => (v ? dt.format(new Date(v)) : '-')

const dlong = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'long', timeZone: 'UTC' })
export const dateLong = (v: string | null) => (v ? dlong.format(new Date(v)) : null)

const LANGS = new Intl.DisplayNames(['pt-BR'], { type: 'language' })
export function language(code: string | null) {
  if (!code) return null
  try {
    return LANGS.of(code) ?? code
  } catch {
    return code
  }
}

export function ratingColor(v: number | null) {
  if (v == null) return 'text-ink-400'
  if (v >= 7.5) return 'text-emerald-400'
  if (v >= 6) return 'text-gold-400'
  return 'text-orange-400'
}
