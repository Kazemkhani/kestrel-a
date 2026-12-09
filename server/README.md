# server/

Lane 1. The FastAPI app (`server/app.py`) and its `Dockerfile` for Cloud Run.

- `GET /healthz` answers `{"ok": true}`.
- Every other path is a plain file from `dist/site/` (made by `scripts/build.py`) when it exists, else from `web/`.
- Run locally: `uv run uvicorn server.app:app --port 8080`. The container listens on the port Cloud Run gives in `PORT`.
- Deploying is WP-04 and needs Amir's "deploy: yes".
