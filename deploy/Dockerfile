# 1) compila o site
FROM node:24-slim AS site
WORKDIR /site
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2) backend + site compilado
FROM python:3.14-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 FORWARDED_ALLOW_IPS=* \
    SEMANTIC_CACHE_DIR=/models HF_HOME=/models/hf
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir --only-binary=:all: -r requirements.txt
COPY backend/ ./
COPY --from=site /site/dist /app/frontend/dist
# usuario sem privilegios: so escreve em media/ e /models
RUN useradd --uid 10001 --create-home app \
    && mkdir -p media/posters media/backdrops /models \
    && chown -R app:app media /models
USER app
EXPOSE 8000
# Um unico processo: o limite de tentativas fica em memoria e o modelo ocupa ~2 GB.
# So o Caddy alcanca esta porta, entao o IP do visitante informado por ele e confiavel.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--no-server-header"]
