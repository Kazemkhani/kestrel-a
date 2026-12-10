# Saqi on Cloud Run (WP-04). Built by scripts/deploy.sh with Cloud Build from the
# repository root after scripts/build.py has written dist/site/ (with version.json).
# The server serves dist/site/ as plain files; nothing else enters the image.
# .dockerignore and .gcloudignore keep private/, var/ and .env files out of the upload.
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:0.11.8 /uv /usr/local/bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 UV_NO_CACHE=1 PORT=8080
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY server/ server/
# Talk to Saqi: /talk, its token route and the agent's tool routes (agent/server.py).
COPY agent/ agent/
COPY dist/site/ dist/site/

# Run as a user that cannot write the application files.
RUN useradd --system --no-create-home --uid 10001 saqi
USER saqi

# --no-server-header: the response does not name the server software.
# --proxy-headers: Cloud Run terminates TLS, so the scheme comes from X-Forwarded-Proto.
CMD ["sh", "-c", "exec /app/.venv/bin/uvicorn server.app:app --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*' --no-server-header"]
