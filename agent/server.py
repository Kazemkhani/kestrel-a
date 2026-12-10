"""Talk to Saqi: the page, its token route and the two tool routes, as one FastAPI router.

server/app.py includes this router before it mounts the site, so these paths win over files:

  GET /talk                               the page (agent/web/talk.html)
  GET /talk/<file>                        its script, style and vendored files (agent/web/)
  GET /api/agent/config                   agent id, languages, the preselected stand-in farm
  GET /api/agent/token                    a short-lived conversation token; the API key stays here
  GET /api/agent/tools/get_morning_line   ?farm=&lang=  the morning line, as the agent may say it
  GET /api/agent/tools/get_farm_history   ?farm=        plots and the forty-year cluster summary

The page's client tools call the two tool routes. Deployed, the same two routes are the targets
of the webhook (server) tools in agent/spec/tools/*.webhook.json.

Farm access follows server/access.py. Stand-in farms (fixtures/farms/, "stand_in": true) are open.
A real farm is answered only with that farm's credential: its farm key in the X-Saqi-Farm-Key
header (the page reads it from the farm's private link and sends it to these routes only, never to
ElevenLabs, never into the agent's prompt or variables), or the owner's session cookie, which the
browser sends by itself after the owner opened the card's private link. Both are passed on to
GET /api/morning-line, which checks them; this router never stores or logs them. An unknown farm,
a real farm without its credential and a refused one all get the same 404 "not available".
No route here returns coordinates or outlines.
"""

from __future__ import annotations

import json
import os
import re
import time
from collections import deque
from pathlib import Path

import httpx
from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse, JSONResponse

from agent import elevenlabs_api, tools
from server.access import TOKEN_HEADER, cookie_name

HERE = Path(__file__).resolve().parent
WEB = HERE / "web"
AGENT_ID_FILE = HERE / "spec" / "agent-id.json"
MORNING_LINE_PATH = "/api/morning-line"
STAND_IN_FARM = "F-00"
LANGS = ["ur", "bn", "ml", "ar", "en"]
FARM_RE = re.compile(r"^[A-Z]-\d{2}$")
TOKENS_PER_WINDOW, WINDOW_SECONDS = 12, 600
FARM_TOKEN_HEADER = TOKEN_HEADER  # "X-Saqi-Farm-Key", as server/access.py reads it

router = APIRouter()
_token_log: dict[str, deque] = {}


def agent_id() -> str | None:
    env = os.environ.get("SAQI_AGENT_ID", "").strip()
    if env:
        return env
    if AGENT_ID_FILE.is_file():
        return json.loads(AGENT_ID_FILE.read_text(encoding="utf-8")).get("agent_id")
    return None


def _bad(message: str, status: int = 400) -> JSONResponse:
    return JSONResponse({"ok": False, "error": message}, status_code=status)


def _farm_ok(farm: str) -> bool:
    return bool(FARM_RE.match(farm))


# ---- the page -----------------------------------------------------------------------------------

@router.get("/talk", include_in_schema=False)
@router.get("/talk/", include_in_schema=False)
def talk_page() -> FileResponse:
    return FileResponse(WEB / "talk.html", media_type="text/html; charset=utf-8")


@router.get("/talk/{rel:path}", include_in_schema=False)
def talk_file(rel: str):
    path = (WEB / rel).resolve()
    if not path.is_file() or WEB not in path.parents or path.suffix == ".html":
        return _bad("not found", 404)
    return FileResponse(path)


# ---- config and token ---------------------------------------------------------------------------

@router.get("/api/agent/config")
def config() -> dict:
    return {
        "agent_id": agent_id(),
        "voice_ready": bool(agent_id() and elevenlabs_api.api_key()),
        "farm": STAND_IN_FARM,
        "farm_is_stand_in": True,
        "stand_in_farms": tools.stand_in_farms(),
        "languages": LANGS,
        "morning_line_source": "calculator",
        "libsamplerate_path": "/talk/vendor/libsamplerate-js-2.1.2/libsamplerate.worklet.js",
    }


def _allow_token(client: str) -> bool:
    now = time.monotonic()
    log = _token_log.setdefault(client, deque())
    while log and now - log[0] > WINDOW_SECONDS:
        log.popleft()
    if len(log) >= TOKENS_PER_WINDOW:
        return False
    log.append(now)
    return True


@router.get("/api/agent/token")
async def token(request: Request) -> JSONResponse:
    aid = agent_id()
    if not aid or not elevenlabs_api.api_key():
        return _bad("the voice is not set up on this server", 503)
    client = request.client.host if request.client else "unknown"
    if not _allow_token(client):
        return _bad("too many conversations from this device; wait a few minutes", 429)
    try:
        tok = await elevenlabs_api.conversation_token(aid)
    except (elevenlabs_api.ElevenLabsError, httpx.HTTPError) as exc:
        status = getattr(exc, "status", 0)
        return _bad(f"ElevenLabs did not give a token (status {status})", 502)
    return JSONResponse({"token": tok}, headers={"cache-control": "no-store"})


# ---- the tools ----------------------------------------------------------------------------------

def _farm_token(request: Request) -> str | None:
    tok = (request.headers.get(FARM_TOKEN_HEADER) or "").strip()
    return tok if 8 <= len(tok) <= 256 and tok.isprintable() else None


async def fetch_morning_line(request: Request, farm: str, lang: str, day: str | None = None) -> dict | None:
    """The calculator's answer, asked in process through its own route and access check.
    None means not available (unknown farm, or a real farm whose credential is missing or refused)."""
    headers, cookies = {}, {}
    key = _farm_token(request)
    if key:
        headers[FARM_TOKEN_HEADER] = key
    session = request.cookies.get(cookie_name(farm))
    if session:
        cookies[cookie_name(farm)] = session
    transport = httpx.ASGITransport(app=request.app)
    async with httpx.AsyncClient(transport=transport, base_url="https://saqi.local", timeout=30.0,
                                 cookies=cookies) as c:
        params = {"farm": farm, "lang": lang, **({"date": day} if day else {})}
        r = await c.get(MORNING_LINE_PATH, params=params, headers=headers)
    if r.status_code in (401, 403, 404):
        return None
    r.raise_for_status()
    return r.json()


@router.get("/api/agent/tools/get_morning_line")
async def get_morning_line(request: Request, farm: str = Query(STAND_IN_FARM), lang: str = Query("en"),
                           day: str | None = Query(None, alias="date", description="YYYY-MM-DD; default today")):
    if not _farm_ok(farm):
        return _bad("farm codes look like F-00")
    if lang not in LANGS:
        return _bad(f"lang must be one of {', '.join(LANGS)}")
    if day is not None and not re.match(r"^\d{4}-\d{2}-\d{2}$", day):
        return _bad("date looks like 2026-12-10")
    try:
        payload = await fetch_morning_line(request, farm, lang, day)
    except (httpx.HTTPError, ValueError):
        view = tools.morning_line_view(None)
        view["error"] = "the calculator did not answer"
        return JSONResponse(view, status_code=502)
    if payload is None:
        return JSONResponse(tools.not_available("get_morning_line", farm), status_code=404)
    view = tools.morning_line_view(payload)
    view["source"] = "Saqi calculator, GET /api/morning-line"
    return JSONResponse(view, headers={"cache-control": "no-store"})


@router.get("/api/agent/tools/get_farm_history")
def get_farm_history(request: Request, farm: str = Query(STAND_IN_FARM)):
    if not _farm_ok(farm):
        return _bad("farm codes look like F-00")
    if not tools.is_stand_in_farm(farm):
        # Real farms' plot links live in private/ and no token check exists here yet, so a real
        # farm's history is not served by this route, with or without a token (agent/README.md).
        return JSONResponse(tools.not_available("get_farm_history", farm), status_code=404)
    try:
        view = tools.farm_history(farm)
    except (OSError, ValueError, KeyError):
        return JSONResponse({"tool": "get_farm_history", "ok": False, "farm": farm,
                             "error": "the map data could not be read", "what_to_do": tools.NO_ANSWER},
                            status_code=502)
    if view is None:
        return JSONResponse(tools.not_available("get_farm_history", farm), status_code=404)
    return JSONResponse(view)
