<div align="center">

# 🎬 Busca Filme

**Catálogo com 4.800 filmes e busca inteligente: descreva o filme do seu jeito, mesmo sem lembrar o nome.**

![React](https://img.shields.io/badge/React-19-61DAFB?style=for-the-badge&logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![Vite](https://img.shields.io/badge/Vite-8-646CFF?style=for-the-badge&logo=vite&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind-4-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)

![Busca](https://img.shields.io/badge/busca-por_significado-f5b041?style=flat-square)
![IA](https://img.shields.io/badge/IA-100%25_local-22c55e?style=flat-square)
![TMDB](https://img.shields.io/badge/dados-TMDB-01B4E4?style=flat-square)
![Login](https://img.shields.io/badge/admin-bcrypt_%2B_JWT-3b82f6?style=flat-square)
![Deploy](https://img.shields.io/badge/deploy-Docker_%2B_Caddy-2496ED?style=flat-square)

</div>

---

## ✨ O que faz

| | |
|---|---|
| 🧠 **Busca por descrição** | *"brinquedos que andam e falam"* → Toy Story; *"menino bruxo numa escola de magia"* → Harry Potter. Em português ou inglês |
| 🎭 **Entende gêneros** | *"filmes de terror"*, *"comédia romântica"*, *"melhores filmes de guerra"* (ordena por nota) |
| 📅 **Entende períodos** | *"terror antes de 2000"*, *"ação entre 1990 e 1999"*, *"comédias dos anos 80"* |
| 🎚️ **Filtros** | Gênero, nota mínima e anos, com ordenação. Tudo fica na URL, então dá para compartilhar a busca |
| 🍿 **Página do filme** | Pôster, sinopse em português, nota, elenco, ficha técnica e **filmes parecidos** |
| 🛠️ **Painel admin** | Cadastro e edição de filmes, envio de pôster, sincronização com o TMDB e histórico de alterações |

## 🧠 Como a busca funciona

1. A frase é interpretada: gêneros e períodos viram **filtros de verdade**.
2. O que sobra vira um vetor de significado, comparado com o vetor de cada filme (título, gêneros, palavras-chave e sinopse).
3. O resultado combina significado, semelhança com título ou diretor e popularidade.

O modelo (`paraphrase-multilingual-mpnet-base-v2`, via `fastembed`) roda **no próprio servidor**, sem API paga.

## 🔐 Segurança

- **Senhas** com bcrypt e sessão em cookie `HttpOnly` + `SameSite=Strict`
- **Força bruta:** bloqueio da conta após tentativas erradas e limite por IP
- **Proteção contra CSRF**, CSP e demais cabeçalhos de segurança
- **Sem cadastro público:** contas de admin só são criadas por quem tem acesso ao servidor
- **Upload de pôster** validado pelo conteúdo real do arquivo

## 🚀 Como rodar

**Requisitos:** Python 3.12+, Node.js 22+, PostgreSQL e uma [chave gratuita do TMDB](https://www.themoviedb.org/settings/api).

1. Clone o projeto:

```bash
git clone https://github.com/Barbosinha04/busca-filme.git
cd busca-filme
```

2. Baixe o dataset [TMDB 5000](https://www.kaggle.com/datasets/tmdb/tmdb-movie-metadata) e coloque `tmdb_5000_movies.csv` e `tmdb_5000_credits.csv` na pasta `data/`.
3. Crie no PostgreSQL um banco chamado `busca_filme`.
4. Prepare o backend (comandos para Windows; no Linux/macOS use `.venv/bin/python` e `cp`):

```powershell
cd backend
copy .env.example .env                          # preencha DATABASE_URL, JWT_SECRET e TMDB_API_KEY
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m scripts.import_csv      # importa os filmes
.venv\Scripts\python -m scripts.create_admin    # cria a conta de administrador
.venv\Scripts\python -m scripts.sync_tmdb       # baixa pôsteres, notas e sinopses em português
.venv\Scripts\python -m uvicorn app.main:app --reload --port 8000
```

5. Em outro terminal, rode o frontend:

```bash
cd frontend
npm install
npm run dev
```

Abra **http://localhost:5173**. O painel fica em `/admin` e a documentação da API em http://localhost:8000/docs.

> Na primeira execução o backend baixa o modelo da busca (~1 GB) e indexa os filmes, o que leva alguns minutos. Até terminar, a busca funciona só por título.
>
> **Windows:** se aparecer `DLL load failed ... O nome do arquivo ou a extensão é muito grande`, crie o ambiente virtual em um caminho mais curto ou ative os caminhos longos (`LongPathsEnabled`).

### Variáveis de ambiente (`backend/.env`)

| Variável | Para que serve |
|---|---|
| `DATABASE_URL` | Conexão com o PostgreSQL |
| `JWT_SECRET` | Assina as sessões (32 caracteres ou mais) |
| `TMDB_API_KEY` | Chave v3 ou token v4 do TMDB |
| `FRONTEND_ORIGIN` | Endereço do site (CORS) |
| `COOKIE_SECURE` | `true` em produção, com HTTPS |
| `SEMANTIC_SEARCH` | `false` desliga a busca por significado |
| `DOCS_ENABLED` | `false` esconde a documentação da API |
| `API_RATE_PER_MINUTE` | Limite de requisições por IP (`0` = sem limite) |

## 🧱 Estrutura

```
backend/
├── app/
│   ├── routers/        rotas públicas, login e administração
│   ├── semantic.py     interpretação da frase e busca por significado
│   ├── security.py     senhas, sessões e limites por IP
│   └── tmdb.py         cliente da API do TMDB
└── scripts/            importação, admin, sincronização e índice
frontend/src/
├── pages/              início, filme, login e painel
├── components/         cards, layout e componentes de interface
└── lib/                cliente da API, autenticação e formatação
deploy/                 Docker Compose, HTTPS com Caddy, backup e guia
```

## 🌐 Publicar na web

**No ar:** https://busca-filme-ten.vercel.app (Vercel + Neon, de graça). Guia em [`deploy/vercel/README.md`](deploy/vercel/README.md).

A pasta `deploy/` traz a configuração para um VPS com Docker, HTTPS automático, firewall e backup diário. O passo a passo está em [`deploy/DEPLOY.md`](deploy/DEPLOY.md).

## Créditos

- Dados e imagens: [TMDB](https://www.themoviedb.org). Este produto usa a API do TMDB, mas não é endossado nem certificado pelo TMDB.
- Projeto de estudo, sem fins comerciais.
