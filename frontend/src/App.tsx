import { lazy, Suspense } from 'react'
import { Route, Routes } from 'react-router-dom'
import { Layout } from './components/Layout'
import { RequireAuth } from './components/RequireAdmin'
import { PageLoader } from './components/ui'
import Home from './pages/Home'
import Login from './pages/Login'
import MoviePage from './pages/MoviePage'
import NotFound from './pages/NotFound'

// Area administrativa carregada sob demanda (visitantes nao baixam esse codigo)
const Dashboard = lazy(() => import('./pages/admin/Dashboard'))
const MovieForm = lazy(() => import('./pages/admin/MovieForm'))
const Account = lazy(() => import('./pages/admin/Account'))

export default function App() {
  return (
    <Suspense fallback={<PageLoader />}>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<Home />} />
          <Route path="filme/:id" element={<MoviePage />} />
          <Route path="entrar" element={<Login />} />
          <Route
            path="admin"
            element={
              <RequireAuth admin>
                <Dashboard />
              </RequireAuth>
            }
          />
          <Route
            path="admin/filmes/novo"
            element={
              <RequireAuth admin>
                <MovieForm />
              </RequireAuth>
            }
          />
          <Route
            path="admin/filmes/:id"
            element={
              <RequireAuth admin>
                <MovieForm key="edit" />
              </RequireAuth>
            }
          />
          <Route
            path="admin/conta"
            element={
              <RequireAuth>
                <Account />
              </RequireAuth>
            }
          />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  )
}
