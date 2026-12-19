#!/bin/bash
# Backup do banco e dos posteres enviados pelo painel. Guarda 14 dias em ~/backups.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
D="$HOME/backups"; mkdir -p "$D"
N="$D/banco-$(date +%F-%H%M).dump"
docker compose exec -T db pg_dump -U busca -d busca_filme -Fc > "$N.parcial"
mv "$N.parcial" "$N"
# os outros posteres podem ser baixados de novo do TMDB; os enviados tem "-" no nome
docker compose exec -T app sh -c 'cd media/posters && find . -name "*-*" -type f | tar -cf - -T -' > "$D/posteres-enviados.parcial"
mv "$D/posteres-enviados.parcial" "$D/posteres-enviados.tar"
find "$D" \( -name "banco-*.dump" -o -name "*.parcial" \) -mtime +14 -delete
echo "$(date) ok: $N"
