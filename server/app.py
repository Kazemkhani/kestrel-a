"""Saqi's small server: a health check and the built site as plain files.

Serves dist/site/ when it exists (made by scripts/build.py), else web/, and the Saqi routes:
GET /api/morning-line (server/morning_api.py) and the farm card at /card/<farm> (server/card.py).
Holds no database and reads no request logs.
The Talk to Saqi routes (/talk and /api/agent/*) come from agent/server.py and are added first,
so they win over plain files.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from agent.server import router as agent_router
from server.access import install_log_filter
from server.card import router as card_router
from server.morning_api import router as morning_router

ROOT = Path(__file__).resolve().parents[1]


def site_dir() -> Path:
    built = ROOT / "dist" / "site"
    return built if built.is_dir() else ROOT / "web"


install_log_filter()  # access logs never keep a key=, code= or token= value

app = FastAPI(title="Saqi", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


app.include_router(morning_router)
app.include_router(card_router)
app.include_router(agent_router)

app.mount("/", StaticFiles(directory=site_dir(), html=True), name="site")
