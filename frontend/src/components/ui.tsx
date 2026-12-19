import { AlertTriangle, Film, Loader2, Star } from 'lucide-react'
import { useState, type ReactNode } from 'react'
import { ratingColor } from '../lib/format'

export function Spinner({ className = '' }: { className?: string }) {
  return <Loader2 className={`animate-spin ${className}`} aria-hidden />
}

export function PageLoader() {
  return (
    <div className="flex min-h-[50vh] items-center justify-center text-ink-400" role="status">
      <Spinner className="size-8" />
      <span className="sr-only">Carregando…</span>
    </div>
  )
}

export function ErrorBox({ children, onRetry }: { children: ReactNode; onRetry?: () => void }) {
  return (
    <div
      role="alert"
      className="flex items-start gap-3 rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-200"
    >
      <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden />
      <div className="flex-1">{children}</div>
      {onRetry && (
        <button className="text-xs font-semibold underline underline-offset-2" onClick={onRetry}>
          Tentar de novo
        </button>
      )}
    </div>
  )
}

export function Rating({ value, count, size = 'sm' }: { value: number | null; count?: number | null; size?: 'sm' | 'lg' }) {
  if (value == null || count === 0) return <span className="text-xs text-ink-400">Sem nota</span>
  const big = size === 'lg'
  return (
    <span className={`inline-flex items-center gap-1 font-semibold ${ratingColor(value)} ${big ? 'text-2xl' : 'text-sm'}`}>
      <Star className={`${big ? 'size-6' : 'size-3.5'} fill-current`} aria-hidden />
      {value.toFixed(1)}
      <span className="sr-only"> de 10</span>
    </span>
  )
}

export function Poster({ src, alt, className = '' }: { src: string | null; alt: string; className?: string }) {
  const [failed, setFailed] = useState(false)
  if (!src || failed) {
    return (
      <div
        className={`flex flex-col items-center justify-center gap-2 bg-gradient-to-br from-ink-700 to-ink-800 p-3 text-center text-ink-400 ${className}`}
        role="img"
        aria-label={alt}
      >
        <Film className="size-8 opacity-60" aria-hidden />
        <span className="line-clamp-3 text-xs font-medium">{alt}</span>
      </div>
    )
  }
  return (
    <img src={src} alt={alt} loading="lazy" decoding="async" onError={() => setFailed(true)} className={`object-cover ${className}`} />
  )
}

export function Pagination({ page, pages, onChange }: { page: number; pages: number; onChange: (p: number) => void }) {
  if (pages <= 1) return null
  const items: (number | '…')[] = []
  const add = (n: number) => items.push(n)
  const window = 1
  for (let i = 1; i <= pages; i++) {
    if (i === 1 || i === pages || Math.abs(i - page) <= window) add(i)
    else if (items[items.length - 1] !== '…') items.push('…')
  }
  return (
    <nav className="flex flex-wrap items-center justify-center gap-1.5" aria-label="Paginação">
      <button className="btn-ghost px-3" disabled={page <= 1} onClick={() => onChange(page - 1)}>
        Anterior
      </button>
      {items.map((it, i) =>
        it === '…' ? (
          <span key={`e${i}`} className="px-2 text-ink-400">
            …
          </span>
        ) : (
          <button
            key={it}
            onClick={() => onChange(it)}
            aria-current={it === page ? 'page' : undefined}
            className={`btn min-w-10 px-3 ${it === page ? 'bg-gold-400 text-ink-950' : 'text-ink-300 hover:bg-ink-700'}`}
          >
            {it}
          </button>
        ),
      )}
      <button className="btn-ghost px-3" disabled={page >= pages} onClick={() => onChange(page + 1)}>
        Próxima
      </button>
    </nav>
  )
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="card flex flex-col items-center gap-2 px-6 py-16 text-center">
      <Film className="size-10 text-ink-600" aria-hidden />
      <h3 className="text-lg font-semibold">{title}</h3>
      {children && <div className="max-w-md text-sm text-ink-400">{children}</div>}
    </div>
  )
}
