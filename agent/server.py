"""Talk to Saqi: the page, its token route and the two tool routes, as one FastAPI router.

server/app.py includes this router before it mounts the site, so these paths win over files:

  GET /talk                               the page (agent/web/talk.html)
  GET /talk/<file>                        its script, style and vendored files (agent/web/)
  GET /api/agent/config                   agent id, how to connect, languages, the stand-in farm
  GET /api/agent/token                    development only (SAQI_AGENT_TOKEN_ROUTE=1): a signed
                                          conversation URL (15 minutes); the API key stays here

Production holds no ElevenLabs key (no API key goes onto Google Cloud). The agent is public and
protected by ElevenLabs' own safeguards (agent/spec/agent.json: an origin allowlist, an Origin
header required, 3-minute calls, 2 at once, 150 a day), and the page connects with the agent id
only. The token route answers 404 unless SAQI_AGENT_TOKEN_ROUTE=1, which is never set in the image.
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
from collections import OrderedDict, deque
from datetime import date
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
LANGS = ["ur", "hi", "bn", "ml", "ar", "en"]
FARM_RE = re.compile(r"^F-\d{2}$")  # the same rule as engine/farms.py FARM_ID
TOKEN_ROUTE_FLAG = "SAQI_AGENT_TOKEN_ROUTE"
# Token rate limits, per client and for the whole server, over one window. The client is
# request.client: the socket peer, or under Cloud Run the caller that uvicorn reads from the
# platform's X-Forwarded-For (server/Dockerfile runs uvicorn with --proxy-headers).
TOKENS_PER_WINDOW, GLOBAL_TOKENS_PER_WINDOW, WINDOW_SECONDS = 12, 40, 600
MAX_CLIENTS_TRACKED = 1000
FARM_TOKEN_HEADER = TOKEN_HEADER  # "X-Saqi-Farm-Key", as server/access.py reads it

router = APIRouter()
_token_log: OrderedDict[str, deque] = OrderedDict()  # client -> times, least recently used first
_global_log: deque = deque()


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


def _real_date(day: str) -> bool:
    """YYYY-MM-DD and a day that exists, so 2026-13-40 is the caller's mistake (400), not a calculator outage (502)."""
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", day):
        return False
    try:
        date.fromisoformat(day)
    except ValueError:
        return False
    return True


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

def token_route_on() -> bool:
    return os.environ.get(TOKEN_ROUTE_FLAG, "") == "1"


@router.get("/api/agent/config")
def config() -> dict:
    aid = agent_id()
    token_mode = token_route_on() and bool(elevenlabs_api.api_key())
    return {
        "agent_id": aid,
        "connect": "token" if token_mode else "public",
        "voice_ready": bool(aid),
        "farm": STAND_IN_FARM,
        "farm_is_stand_in": True,
        "stand_in_farms": tools.stand_in_farms(),
        "languages": LANGS,
        "morning_line_source": "calculator",
        "libsamplerate_path": "/talk/vendor/libsamplerate-js-2.1.2/libsamplerate.worklet.js",
    }


def _prune(log: deque, now: float) -> None:
    while log and now - log[0] > WINDOW_SECONDS:
        log.popleft()


def _allow_token(client: str) -> bool:
    """At most TOKENS_PER_WINDOW per client and GLOBAL_TOKENS_PER_WINDOW in all, per window. The
    per-client table is bounded: idle clients are dropped, then the least recently seen ones."""
    now = time.monotonic()
    _prune(_global_log, now)
    for key in [k for k, v in _token_log.items() if not v or now - v[-1] > WINDOW_SECONDS]:
        del _token_log[key]
    log = _token_log.pop(client, deque())
    _prune(log, now)
    _token_log[client] = log  # most recently used last
    while len(_token_log) > MAX_CLIENTS_TRACKED:
        _token_log.popitem(last=False)
    if len(log) >= TOKENS_PER_WINDOW or len(_global_log) >= GLOBAL_TOKENS_PER_WINDOW:
        return False
    log.append(now)
    _global_log.append(now)
    return True


@router.get("/api/agent/token")
async def token(request: Request) -> JSONResponse:
    if not token_route_on():
        return _bad("not found", 404)
    aid = agent_id()
    if not aid or not elevenlabs_api.api_key():
        return _bad("the voice is not set up on this server", 503)
    client = request.client.host if request.client else "unknown"
    if not _allow_token(client):
        return _bad("too many conversations started; wait a few minutes", 429)
    try:
        url = await elevenlabs_api.conversation_url(aid)
    except (elevenlabs_api.ElevenLabsError, httpx.HTTPError) as exc:
        status = getattr(exc, "status", 0)
        return _bad(f"ElevenLabs did not give a conversation URL (status {status})", 502)
    return JSONResponse({"signed_url": url}, headers={"cache-control": "no-store"})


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
    if day is not None and not _real_date(day):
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
