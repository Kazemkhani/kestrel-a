# The one Saqi image (WP-04). scripts/deploy.sh builds it with Cloud Build from the repository root:
#   docker build -f server/Dockerfile .
# after scripts/build.py has written dist/site/ (with version.json). .gcloudignore and .dockerignore
# are allow-lists of the same folders, so private/, var/, .env files and keys never leave the laptop.
# No ElevenLabs or other API key is in the image or its environment: /talk connects to the public
# agent by its id (agent/server.py), and the audio is pre-made.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.8 /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_NO_CACHE=1 PORT=8080
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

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
# Talk to Saqi: /talk, its config and the agent's tool routes (agent/server.py).
COPY agent/ agent/
COPY dist/site/ dist/site/

# Run as a user that cannot write the application files; only var/ (live weather records) is writable.
RUN useradd --system --no-create-home --uid 10001 saqi && mkdir -p /app/var && chown saqi /app/var
USER saqi

# --proxy-headers with --forwarded-allow-ips='*': Cloud Run terminates TLS and its front end is the
# only way in, so the scheme and the caller's address come from X-Forwarded-Proto and -For.
# --no-server-header: the response does not name the server software.
CMD ["sh", "-c", "exec /app/.venv/bin/uvicorn server.app:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*' --no-server-header"]
