# Multi-stage build for Mycelium (linux/arm64 and linux/amd64)

# --- Stage 1: build the Vite React glass-box UI ---
FROM node:22-slim AS ui-build

WORKDIR /src/ui
COPY ui/package.json ui/package-lock.json ./
RUN npm ci
COPY ui/ ./
RUN npm run build

# --- Stage 2: Python FastAPI backend + built UI + driver cache ---
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MYCELIUM_HOST=0.0.0.0 \
    MYCELIUM_PORT=8765 \
    MYCELIUM_DB=/data/mycelium.db \
    MYCELIUM_DRIVER_CACHE=/app/backend/data/drivers \
    MYCELIUM_UI_DIST=/app/ui/dist \
    MYCELIUM_LLM_CACHE=/data/llm_cache.json \
    MYCELIUM_SEED=biryani \
    MYCELIUM_LLM=cached \
    MYCELIUM_AUTO_STORY=1 \
    MYCELIUM_PUBLIC=0

WORKDIR /app

# Install the backend package from source (works on arm64 and amd64 without extra build deps)
COPY backend/pyproject.toml /app/backend/pyproject.toml
COPY backend/mycelium /app/backend/mycelium
RUN pip install --no-cache-dir ./backend \
    && rm -rf /app/backend/mycelium /app/backend/pyproject.toml

# Copy bundled driver cache, the shipped cache of real LLM outputs (data/llm_cache.seed.json) and the built UI
COPY backend/data /app/backend/data
ENV MYCELIUM_LLM_SEED=/app/backend/data/llm_cache.seed.json
COPY --from=ui-build /src/ui/dist /app/ui/dist

# Non-root user + persistent /data (UI and LLM cache paths come from the env above)
RUN set -eu; \
    groupadd --gid 10001 mycelium; \
    useradd --uid 10001 --gid mycelium --no-log-init --home-dir /app --shell /usr/sbin/nologin mycelium; \
    mkdir -p /data; \
    chown -R mycelium:mycelium /data /app

USER mycelium

VOLUME ["/data"]
EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; p = os.environ.get('MYCELIUM_PORT') or os.environ.get('PORT') or '8765'; urllib.request.urlopen(f'http://127.0.0.1:{p}/api/health', timeout=3)" || exit 1

CMD ["python", "-m", "mycelium.api.run"]
