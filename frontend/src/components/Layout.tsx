import { Clapperboard, LogOut, Settings, Shield } from 'lucide-react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../lib/auth'

export function Layout() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  return (
    <div className="flex min-h-svh flex-col">
      <a href="#conteudo" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 btn-primary">
        Pular para o conteúdo
      </a>
      <header className="sticky top-0 z-40 border-b border-ink-700/60 bg-ink-900/80 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-7xl items-center gap-4 px-4 sm:px-6">
          <Link to="/" className="flex items-center gap-2 font-display text-lg font-bold">
            <span className="grid size-8 place-items-center rounded-lg bg-gold-400 text-ink-950">
              <Clapperboard className="size-4.5" aria-hidden />
            </span>
            Busca<span className="text-gold-400">Filme</span>
          </Link>
          <nav className="ml-auto flex items-center gap-1 text-sm">
            {user?.is_admin && (
              <NavLink
                to="/admin"
                className={({ isActive }) =>
                  `btn px-3 ${isActive ? 'bg-ink-700 text-gold-300' : 'text-ink-300 hover:bg-ink-800 hover:text-ink-100'}`
                }
              >
                <Shield className="size-4" aria-hidden />
                <span className="hidden sm:inline">Administração</span>
              </NavLink>
            )}
            {user && (
              <>
                <NavLink
                  to="/admin/conta"
                  className="btn px-3 text-ink-300 hover:bg-ink-800 hover:text-ink-100"
                  title="Minha conta"
                >
                  <Settings className="size-4" aria-hidden />
                  <span className="sr-only">Minha conta</span>
                </NavLink>
                <button
                  className="btn px-3 text-ink-300 hover:bg-ink-800 hover:text-ink-100"
                  onClick={async () => {
                    await logout()
                    navigate('/')
                  }}
                  title="Sair"
                >
                  <LogOut className="size-4" aria-hidden />
                  <span className="hidden sm:inline">Sair</span>
                </button>
              </>
            )}
          </nav>
        </div>
      </header>

      <main id="conteudo" className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-ink-700/60 py-8 text-center text-xs text-ink-400">
        <p>
          Dados e imagens de filmes fornecidos pelo{' '}
          <a href="https://www.themoviedb.org/" target="_blank" rel="noreferrer" className="text-ink-300 hover:text-gold-300">
            TMDB
          </a>
          . Este site usa a API do TMDB, mas não é endossado nem certificado por ele.
        </p>
        {!user && (
          <Link to="/entrar" className="mt-2 inline-block text-ink-600 hover:text-ink-300">
            Área administrativa
          </Link>
        )}
      </footer>
    </div>
  )
}
