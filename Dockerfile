# Two stages: build the React pages with Node, then run the API (which also serves them) with Python.
FROM node:24-slim AS site
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY index.html vite.config.js ./
COPY public public
COPY shared shared
COPY src src
RUN npm run build

FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:0.13 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never MODEL_DIR=/app/models
COPY pyproject.toml uv.lock .python-version ./
RUN uv sync --frozen --no-dev --no-install-project
COPY api api
COPY knowledge knowledge
COPY shared shared
COPY --from=site /app/dist dist
# Download the search model at build time, so the first question is not slow and nothing is fetched at run time.
RUN uv run --no-sync python -c "from api.search import embedder; embedder()"
RUN useradd --create-home --uid 10001 app && mkdir -p data && chown app data
USER app
ENV APP_ENV=production LISTEN_HOST=0.0.0.0 API_PORT=3001 DATABASE_PATH=/app/data/sahulat.db
EXPOSE 3001
HEALTHCHECK --interval=30s --timeout=5s CMD ["uv", "run", "--no-sync", "python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:3001/api/services')"]
CMD ["uv", "run", "--no-sync", "python", "-m", "api"]
