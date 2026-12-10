"""Saqi's small server: a health check and the built site as plain files.

Serves dist/site/ when it exists (made by scripts/build.py), else web/, and the Saqi routes:
GET /api/morning-line (server/morning_api.py) and the farm card at /card/<farm> (server/card.py).
Holds no database and reads no request logs. Every 404 outside /api/ is the one page server/not_found.html.
The Talk to Saqi routes (/talk and /api/agent/*) come from agent/server.py and are added first,
so they win over plain files.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from agent.server import router as agent_router
from server.access import install_log_filter
from server.card import router as card_router
from server.morning_api import router as morning_router

ROOT = Path(__file__).resolve().parents[1]
NOT_FOUND_PAGE = (Path(__file__).with_name("not_found.html")).read_text(encoding="utf-8")
NOT_FOUND_HEADERS = {"Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff", "Cache-Control": "no-store"}


def site_dir() -> Path:
    built = ROOT / "dist" / "site"
    return built if built.is_dir() else ROOT / "web"


install_log_filter()  # access logs never keep a key=, code= or token= value

app = FastAPI(title="Saqi", docs_url=None, redoc_url=None, openapi_url=None)


@app.exception_handler(StarletteHTTPException)
async def not_found_page(request: Request, exc: StarletteHTTPException):
    """A page's 404 is one calm branded page with the same bytes for every path, so an unknown farm, a real farm
    without its key and a missing page cannot be told apart. The API routes keep their JSON answers."""
    if exc.status_code == 404 and not request.url.path.startswith("/api/"):
        return HTMLResponse(NOT_FOUND_PAGE, status_code=404, headers=NOT_FOUND_HEADERS)
    return await http_exception_handler(request, exc)


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


app.include_router(morning_router)
app.include_router(card_router)
app.include_router(agent_router)

app.mount("/", StaticFiles(directory=site_dir(), html=True), name="site")
