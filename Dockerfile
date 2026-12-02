# syntax=docker/dockerfile:1.7
# One image runs both processes:
#   API:    uvicorn backend.app.main:app ...   (default command; also serves the built frontend)
#   Worker: python -m backend.app.worker

# --- Frontend build ----------------------------------------------------------------
FROM node:22-slim AS frontend
WORKDIR /app
COPY package.json package-lock.json ./
COPY frontend/package.json frontend/
RUN npm ci --no-audit --no-fund
COPY frontend frontend
RUN npm run build --workspace frontend

# --- Runtime -----------------------------------------------------------------------
FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
# Playwright's bundled Node driver needs libatomic; --with-deps adds Chromium's own libraries.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && pip install --root-user-action=ignore -r backend/requirements.txt \
    && python -m playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/* /root/.cache

RUN useradd --create-home --uid 10001 scrapable \
    && mkdir -p /app/backend/data \
    && chown scrapable /app/backend/data

COPY backend/app backend/app
COPY backend/alembic.ini backend/alembic.ini
COPY backend/migrations backend/migrations
COPY --from=frontend /app/frontend/dist frontend/dist

ENV SCRAPABLE_ENVIRONMENT=production \
    SCRAPABLE_LOG_FORMAT=json \
    SCRAPABLE_STATIC_DIR=/app/frontend/dist \
    SCRAPABLE_BACKEND_HOST=0.0.0.0

USER scrapable
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/system/health', timeout=4)"

# --proxy-headers: behind a load balancer, rate limits and logs need the real client address.
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
