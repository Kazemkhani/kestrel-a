"""A thin ElevenLabs API client for the agent scripts and the token route.

The key is read from the environment variable ELEVENLABS_API_KEY at call time and goes only into
the `xi-api-key` request header. It is never returned, printed, logged or written to a file, and
errors raised here carry the HTTP status and the API's error text with the key removed.

Endpoints used (read from https://api.elevenlabs.io/openapi.json on 10 December 2026):
  POST  /v1/convai/agents/create            GET/PATCH /v1/convai/agents/{agent_id}
  GET   /v1/convai/agents?search=           POST /v1/convai/tools, PATCH /v1/convai/tools/{id}
  GET   /v1/convai/tools?search=
  GET   /v1/convai/conversation/get-signed-url?agent_id=
"""

from __future__ import annotations

import os

import httpx

API = "https://api.elevenlabs.io"
KEY_ENV = "ELEVENLABS_API_KEY"


class ElevenLabsError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"ElevenLabs answered {status}: {message}")
        self.status = status


def api_key() -> str | None:
    key = os.environ.get(KEY_ENV, "").strip()
    return key or None


def _clean(text: str, key: str | None) -> str:
    text = text[:600]
    return text.replace(key, "[key removed]") if key else text


def request(method: str, path: str, *, params: dict | None = None, json: dict | None = None,
            timeout: float = 30.0) -> dict:
    key = api_key()
    if not key:
        raise ElevenLabsError(0, f"{KEY_ENV} is not set in this shell")
    r = httpx.request(method, API + path, params=params, json=json, timeout=timeout,
                      headers={"xi-api-key": key, "accept": "application/json"})
    if r.status_code >= 400:
        raise ElevenLabsError(r.status_code, _clean(r.text, key))
    return r.json() if r.content else {}


async def conversation_url(agent_id: str) -> str:
    """A signed WebSocket URL, valid 15 minutes, for one conversation (development only).
    A WebSocket carries the browser's Origin, which the agent's allowlist checks."""
    key = api_key()
    if not key:
        raise ElevenLabsError(0, f"{KEY_ENV} is not set on this server")
    async with httpx.AsyncClient(timeout=15.0) as client:
        r = await client.get(API + "/v1/convai/conversation/get-signed-url", params={"agent_id": agent_id},
                             headers={"xi-api-key": key})
    if r.status_code >= 400:
        raise ElevenLabsError(r.status_code, "the request was refused")
    url = (r.json() or {}).get("signed_url")
    if not isinstance(url, str) or not url.startswith("wss://"):
        raise ElevenLabsError(502, "the answer had no signed URL")
    return url


def signed_url(agent_id: str) -> str:
    """A signed WebSocket URL for a private agent (used by agent/converse.py, never by the page)."""
    return request("GET", "/v1/convai/conversation/get-signed-url", params={"agent_id": agent_id})["signed_url"]
