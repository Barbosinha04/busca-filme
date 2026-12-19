# Publicar de graça na Vercel

Site e API na Vercel (Hobby), banco no Neon (Free), imagens direto do TMDB. A busca usa um modelo menor que o do VPS.
O envio de pôster e a sincronização em massa ficam desligados (não há disco nem processo em segundo plano).

## Atualizar o site

Com o Python do venv, na raiz do projeto:

```powershell
python deploy\vercel\empacotar.py
cd deploy\vercel\pacote
npx vercel deploy --prod
```

O banco da nuvem não é alterado.

## Administrador

```powershell
python deploy\vercel\criar_admin.py --username SEU_USUARIO
```

## Variáveis de produção

`DATABASE_URL` (criada pelo Neon), `JWT_SECRET`, `TMDB_API_KEY`, `FRONTEND_ORIGIN`, `SERVERLESS=true`, `COOKIE_SECURE=true`,
`DOCS_ENABLED=false`, `API_RATE_PER_MINUTE=240`, `SEMANTIC_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`,
`SEMANTIC_MODEL_DIR=modelo`, `SEMANTIC_BASE_FILE=vetores.npz`, `FRONTEND_DIST=site` e `VERCEL_SUPPORT_LARGE_FUNCTIONS=1`
(a função passa do tamanho padrão; o suporte está em beta).

Para montar do zero: `empacotar.py`, criar o projeto e o Neon, definir as variáveis, `enviar_banco.py` e publicar.
