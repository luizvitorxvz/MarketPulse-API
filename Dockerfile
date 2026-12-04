# =============================================================================
# MarketPulse API - Dockerfile multi-stage (Marco 2)
# Base: python:3.11-alpine (imagem leve, menor superfície de ataque)
# =============================================================================

# -----------------------------------------------------------------------------
# ESTÁGIO 1 (builder): instala as dependências numa pasta isolada (/install)
# -----------------------------------------------------------------------------
FROM python:3.11-alpine AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

# requirements.txt antes do código: a camada de dependências fica em cache
# e só é refeita quando as dependências mudam
COPY requirements.txt .
RUN pip install --prefix=/install -r requirements.txt

# -----------------------------------------------------------------------------
# ESTÁGIO 2 (runtime): só o Python, as dependências prontas e o código da API
# -----------------------------------------------------------------------------
FROM python:3.11-alpine

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8000

WORKDIR /app

# Dependências já instaladas no estágio 1 (sem pip cache nem arquivos de build)
COPY --from=builder /install /usr/local

# Somente o código da aplicação (testes, README e Postman ficam fora da imagem)
COPY app ./app

# Executa como usuário sem privilégios de root
RUN addgroup -S api && adduser -S -G api api
USER api

EXPOSE 8000

# Servidor de produção: Uvicorn (ASGI).
# - porta lida de $PORT (o Render injeta a dele; localmente usa 8000);
# - 1 worker porque os dados ficam em memória: vários processos teriam
#   estoques diferentes entre si; 1 worker também respeita os 512 MB do plano free;
# - --proxy-headers: o HTTPS termina no proxy reverso do Render.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1 --proxy-headers --forwarded-allow-ips='*'"]
