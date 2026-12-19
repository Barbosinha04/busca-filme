import { motion } from 'motion/react'
import { Link } from 'react-router-dom'
import type { MovieCard as M } from '../lib/api'
import { displayTitle, genreLabel, year } from '../lib/format'
import { Poster, Rating } from './ui'

export function MovieCard({ movie, index = 0 }: { movie: M; index?: number }) {
  const title = displayTitle(movie)
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, delay: Math.min(index, 12) * 0.025 }}
    >
      <Link
        to={`/filme/${movie.id}`}
        className="group block rounded-xl focus-visible:outline-offset-4"
        aria-label={`${title}${year(movie.release_date) ? ` (${year(movie.release_date)})` : ''}`}
      >
        <div className="relative aspect-[2/3] overflow-hidden rounded-xl border border-ink-700 bg-ink-800 shadow-lg shadow-black/30 transition duration-300 group-hover:-translate-y-1 group-hover:border-gold-400/60 group-hover:shadow-gold-400/10">
          <Poster
            src={movie.poster_url}
            alt={title}
            className="size-full transition duration-500 group-hover:scale-105"
          />
          <div className="absolute left-2 top-2 rounded-md bg-ink-950/80 px-1.5 py-0.5 backdrop-blur">
            <Rating value={movie.vote_average} count={movie.vote_count} />
          </div>
        </div>
        <div className="mt-2.5 px-0.5">
          <h3 className="line-clamp-2 text-sm font-semibold leading-snug text-ink-100 group-hover:text-gold-300">
            {title}
          </h3>
          <p className="mt-0.5 truncate text-xs text-ink-400">
            {[year(movie.release_date), movie.genres.slice(0, 2).map(genreLabel).join(', ')].filter(Boolean).join(' · ')}
          </p>
        </div>
      </Link>
    </motion.div>
  )
}

export function MovieCardSkeleton() {
  return (
    <div className="animate-pulse" aria-hidden>
      <div className="aspect-[2/3] rounded-xl bg-ink-800" />
      <div className="mt-2.5 h-4 w-4/5 rounded bg-ink-800" />
      <div className="mt-1.5 h-3 w-1/2 rounded bg-ink-800" />
    </div>
  )
}
