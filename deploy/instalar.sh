#!/bin/bash
# Publica ou atualiza o site. Rodar no servidor, como usuario "deploy".
set -euo pipefail
umask 077
cd "$(dirname "$0")"
DADOS="$(cd .. && pwd)/dados"

if [ ! -f .env ]; then
  read -rp "Dominio, sem https:// e sem www (ex.: meusite.com.br): " DOMINIO
  [[ "$DOMINIO" =~ ^[a-z0-9-]+(\.[a-z0-9-]+)+$ ]] || { echo "Dominio invalido."; exit 1; }
  read -rsp "Chave do TMDB (nao aparece na tela): " CHAVE; echo
  [[ "$CHAVE" =~ ^[A-Za-z0-9._-]+$ ]] || { echo "Chave invalida."; exit 1; }
  cat > .env <<C
DOMAIN=$DOMINIO
TMDB_API_KEY=$CHAVE
JWT_SECRET=$(openssl rand -hex 48)
APP_DB_PASSWORD=$(openssl rand -hex 32)
DB_ADMIN_PASSWORD=$(openssl rand -hex 32)
C
  echo "Segredos novos gerados em deploy/.env"
fi
# lidos por usuarios de dentro dos containers (nao contem segredos)
chmod 644 Caddyfile; chmod 755 db-init.sh

docker compose build --pull app
docker compose up -d --wait db

# primeira vez: carrega o catalogo ANTES de o app criar tabelas vazias
TEM=$(docker compose exec -T db psql -U busca -d busca_filme -Atc "select to_regclass('public.movies') is not null")
if [ "$TEM" = f ]; then
  [ -f "$DADOS/banco.dump" ] || { echo "Falta $DADOS/banco.dump"; exit 1; }
  echo "Carregando o banco..."
  docker compose exec -T db pg_restore -U busca -d busca_filme --no-owner --no-privileges --single-transaction < "$DADOS/banco.dump"
fi
if [ -f "$DADOS/media.tar" ]; then
  echo "Carregando imagens..."
  docker compose run --rm -T --no-deps app tar -xf - --no-same-permissions -C /app/backend/media < "$DADOS/media.tar"
  mv "$DADOS/media.tar" "$DADOS/media.carregado.tar"
fi

docker compose up -d --wait --wait-timeout 300
docker image prune -f >/dev/null

# backup diario as 3h
LINHA="0 3 * * * /bin/bash $PWD/backup.sh >> $HOME/backup.log 2>&1"
{ crontab -l 2>/dev/null | grep -vF "$PWD/backup.sh" || true; echo "$LINHA"; } | crontab -

docker compose ps
echo "No ar: https://$(sed -n 's/^DOMAIN=//p' .env)"
