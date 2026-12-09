# Build from the repository root: docker build -f server/Dockerfile .
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.8 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY server/ server/
COPY dist/site/ dist/site/
ENV PYTHONUNBUFFERED=1
CMD ["sh", "-c", "uv run --no-sync uvicorn server.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
