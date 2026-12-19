import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Em desenvolvimento o Vite repassa /api e /media para o backend (FastAPI na porta 8000).
// Assim tudo fica na mesma origem e o cookie de sessao (SameSite=Strict) funciona.
const backend = 'http://127.0.0.1:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      '/api': backend,
      '/media': backend,
    },
  },
})
