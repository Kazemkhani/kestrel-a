"""Talk to Saqi: the page, its token route and the two tool routes, as one FastAPI router.

server/app.py includes this router before it mounts the site, so these paths win over files:

  GET /talk                               the page (agent/web/talk.html)
  GET /talk/<file>                        its script, style and vendored files (agent/web/)
  GET /api/agent/config                   agent id, languages, the preselected stand-in farm
  GET /api/agent/token                    a short-lived conversation token; the API key stays here
  GET /api/agent/tools/get_morning_line   ?farm=&lang=  the morning line, as the agent may say it
  GET /api/agent/tools/get_farm_history   ?farm=        plots and the forty-year cluster summary
  GET /api/agent/stub/morning-line        ?farm=&lang=  the CONTRACT STUB, shown openly

The page's client tools call the two tool routes. Deployed, the same two routes are the targets
of the webhook (server) tools in agent/spec/tools/*.webhook.json.

Farm access. Stand-in farms (data/farms/<code>.json with "fixture": true) are open. A real farm is
answered only when the request carries that farm's access token in the X-Saqi-Farm-Token header,
which the page reads from the farm's private link and sends to these routes only: never to
ElevenLabs, never into the agent's prompt or variables. The token is passed on to the calculator
(GET /api/morning-line) and checked there; this router never stores or logs it. An unknown farm,
a real farm without its token and a refused token all get the same 404 "not available" answer.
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

from agent import elevenlabs_api, stub_morning_line, tools

HERE = Path(__file__).resolve().parent
WEB = HERE / "web"
AGENT_ID_FILE = HERE / "spec" / "agent-id.json"
MORNING_LINE_PATH = "/api/morning-line"
STAND_IN_FARM = "F-00"
LANGS = ["ur", "bn", "ml", "ar", "en"]
FARM_RE = re.compile(r"^[A-Z]-\d{2}$")
TOKENS_PER_WINDOW, WINDOW_SECONDS = 12, 600
FARM_TOKEN_HEADER = "X-Saqi-Farm-Token"
# How the calculator expects the token. ASSUMPTION until wp/morning-line lands: a query parameter
# "token" and the same header; change only here if its route names it differently.
CALCULATOR_TOKEN_PARAM = "token"

router = APIRouter()
_token_log: dict[str, deque] = {}


def agent_id() -> str | None:
    env = os.environ.get("SAQI_AGENT_ID", "").strip()
    if env:
        return env
    if AGENT_ID_FILE.is_file():
        return json.loads(AGENT_ID_FILE.read_text(encoding="utf-8")).get("agent_id")
    return None


def has_route(app, path: str) -> bool:
    return any(getattr(r, "path", None) == path for r in app.routes)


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
def config(request: Request) -> dict:
    real = has_route(request.app, MORNING_LINE_PATH)
    return {
        "agent_id": agent_id(),
        "voice_ready": bool(agent_id() and elevenlabs_api.api_key()),
        "farm": STAND_IN_FARM,
        "farm_is_stand_in": True,
        "stand_in_farms": tools.stand_in_farms(),
        "languages": LANGS,
        "morning_line_source": "calculator" if real else "contract stub",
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


async def fetch_morning_line(app, farm: str, lang: str, farm_token: str | None = None) -> tuple[dict | None, str]:
    """The calculator's answer when its route is on this app, else the contract stub.
    None means not available (unknown farm, or a real farm whose token is missing or refused)."""
    stand_in = tools.is_stand_in_farm(farm)
    if not stand_in and not farm_token:
        return None, "access rule"
    if has_route(app, MORNING_LINE_PATH):
        params, headers = {"farm": farm, "lang": lang}, {}
        if farm_token:
            params[CALCULATOR_TOKEN_PARAM] = farm_token
            headers[FARM_TOKEN_HEADER] = farm_token
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://saqi.local", timeout=20.0) as c:
            r = await c.get(MORNING_LINE_PATH, params=params, headers=headers)
        if r.status_code in (401, 403, 404):
            return None, "calculator"
        r.raise_for_status()
        return r.json(), "calculator"
    if not stand_in:
        return None, "contract stub"  # the stub never answers for a real farm
    return stub_morning_line.morning_line(farm, lang), "contract stub"


@router.get("/api/agent/tools/get_morning_line")
async def get_morning_line(request: Request, farm: str = Query(STAND_IN_FARM), lang: str = Query("en")):
    if not _farm_ok(farm):
        return _bad("farm codes look like F-00")
    if lang not in LANGS:
        return _bad(f"lang must be one of {', '.join(LANGS)}")
    try:
        payload, source = await fetch_morning_line(request.app, farm, lang, _farm_token(request))
    except (httpx.HTTPError, ValueError):
        view = tools.morning_line_view(None)
        view["error"] = "the calculator did not answer"
        return JSONResponse(view, status_code=502)
    if payload is None:
        return JSONResponse(tools.not_available("get_morning_line", farm), status_code=404)
    view = tools.morning_line_view(payload)
    view["source"] = source
    return JSONResponse(view)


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


@router.get("/api/agent/stub/morning-line")
def stub_route(farm: str = Query(STAND_IN_FARM), lang: str = Query("en")):
    if not _farm_ok(farm) or lang not in LANGS:
        return _bad("farm like F-00 and lang one of " + ", ".join(LANGS))
    payload = stub_morning_line.morning_line(farm, lang) if tools.is_stand_in_farm(farm) else None
    if payload is None:
        return _bad(f"the stub knows only {', '.join(stub_morning_line.FARMS)}", 404)
    return JSONResponse(payload)
