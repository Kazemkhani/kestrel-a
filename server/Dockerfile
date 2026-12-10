# Build from the repository root: docker build -f server/Dockerfile .
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.8 /uv /bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY server/ server/
# The morning line and the farm card read these at run time (engine/morning.py, server/card.py, voice/).
COPY engine/ engine/
COPY voice/ voice/
COPY fixtures/farms/ fixtures/farms/
COPY fixtures/weather/ fixtures/weather/
COPY cluster/ cluster/
COPY web/card/ web/card/
COPY vendor/ vendor/
COPY data/voice/ data/voice/
COPY data/audio/ data/audio/
# Talk to Saqi: /talk, its token route and the agent's tool routes (agent/server.py).
COPY agent/ agent/
COPY dist/site/ dist/site/
ENV PYTHONUNBUFFERED=1
CMD ["sh", "-c", "uv run --no-sync uvicorn server.app:app --host 0.0.0.0 --port ${PORT:-8080}"]
