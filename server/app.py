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
from starlette.middleware.gzip import GZipMiddleware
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

# The site's public text goes out compressed (the map's vigour.json is 500 KB as text, about 40 KB compressed), so
# a page stays light on a phone on 4G. Pictures, sound and fonts are compressed already and pass through untouched.
# A farm's answers (/api/ and /card/<farm>) are never compressed: they can carry a private farm's numbers next to
# what a visitor sends, and they keep their own Vary header exactly.
ALREADY_COMPRESSED = (".webp", ".png", ".jpg", ".jpeg", ".mp3", ".m4a", ".mp4", ".woff2", ".ico")


class TextGZip:
    def __init__(self, inner):
        self.inner = inner
        self.gzip = GZipMiddleware(inner, minimum_size=1024)

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "").lower()
        private = path.startswith("/api/") or (path.startswith("/card/") and not path.startswith("/card/assets/"))
        if scope["type"] == "http" and not private and not path.endswith(ALREADY_COMPRESSED):
            await self.gzip(scope, receive, send)
        else:
            await self.inner(scope, receive, send)


app.add_middleware(TextGZip)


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
