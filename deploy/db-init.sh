#!/bin/bash
# Roda uma vez, na criacao do banco: o site usa um usuario comum, nao o superusuario.
set -euo pipefail
psql -v ON_ERROR_STOP=1 -v senha="$APP_DB_PASSWORD" -U postgres <<'SQL'
CREATE ROLE busca LOGIN PASSWORD :'senha' NOSUPERUSER NOCREATEDB NOCREATEROLE;
CREATE DATABASE busca_filme OWNER busca;
REVOKE CONNECT ON DATABASE busca_filme FROM PUBLIC;
SQL
