# The API image. Build from the repo root: docker build -f apps/api/Dockerfile -t free-english-api .
# On start it brings the database to the newest schema, then serves on :8000 as an unprivileged user.
FROM ghcr.io/astral-sh/uv:0.11.7 AS uv

FROM python:3.12-slim AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
# Dependencies first (cached while only the code changes)
COPY pyproject.toml uv.lock ./
COPY apps/api/pyproject.toml apps/api/
COPY packages/srs/pyproject.toml packages/srs/
COPY tools/media/pyproject.toml tools/media/
COPY infra/pyproject.toml infra/
RUN mkdir -p apps/api/src/free_english_api packages/srs/src/free_english_srs \
 && uv sync --frozen --no-dev --package free-english-api --no-install-workspace
COPY apps/api apps/api
COPY packages/srs packages/srs
RUN uv sync --frozen --no-dev --package free-english-api --no-editable

FROM python:3.12-slim
RUN useradd --system --uid 10001 --home /app api
WORKDIR /app
COPY --from=build /app/.venv /app/.venv
COPY content/lessons /app/content/lessons
ENV PATH=/app/.venv/bin:$PATH PYTHONUNBUFFERED=1 FREE_ENGLISH_CONTENT_DIR=/app/content
USER api
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"
CMD ["sh", "-c", "python -m free_english_api.migrate && exec uvicorn free_english_api.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'"]
