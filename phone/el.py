"""Tiny ElevenLabs client for the Saqi phone line. Python standard library only.

Keys are read from the environment, or from an env file outside the repository
(default ~/.config/saqi/phone.env, override with SAQI_PHONE_ENV=/path/to/file). They go only into request headers and are never printed, logged or written.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.elevenlabs.io"
ENV_FILE = Path(os.environ.get("SAQI_PHONE_ENV", Path.home() / ".config" / "saqi" / "phone.env"))


class ElevenLabsError(RuntimeError):
    def __init__(self, status: int, message: str):
        super().__init__(f"ElevenLabs answered {status}: {message}")
        self.status = status


def _file_env() -> dict:
    env = {}
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.split(" #")[0].strip().strip("'\"")
    return env


_FENV = _file_env()


def cfg(name: str) -> str:
    return os.environ.get(name) or _FENV.get(name, "")


def _clean(text: str) -> str:
    text = text[:600]
    for secret in (cfg("ELEVENLABS_API_KEY"), cfg("TWILIO_LIVE_AUTH_TOKEN")):
        if secret:
            text = text.replace(secret, "[removed]")
    return text


def request(method: str, path: str, *, params: dict | None = None, body: dict | None = None,
            timeout: float = 60.0) -> dict:
    key = cfg("ELEVENLABS_API_KEY")
    if not key:
        raise ElevenLabsError(0, f"ELEVENLABS_API_KEY not found in the environment or {ENV_FILE}")
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "xi-api-key": key, "accept": "application/json", "content-type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise ElevenLabsError(e.code, _clean(e.read().decode("utf-8", "replace"))) from None
