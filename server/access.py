"""Who may read a farm through the public service, and how a secret never lands in a URL.

- A stand-in farm (fixtures/farms/, "stand_in": true) is public.
- A real farm (the private registry) is served only to a caller who proves it is that farm's:
  * a farm token in the header X-Saqi-Farm-Key (for programs, such as the voice agent's server); or
  * a session cookie `saqi_farm_<F-nn>` (HttpOnly, Secure, SameSite=Strict), which the owner's browser
    gets by opening a private link /card/<farm>?code=<code>. The code is short-lived and single-use:
    /card/<farm> exchanges it for the cookie and redirects to the clean URL, so no secret stays in
    history, logs or Referer headers.
  A token or code in the query string (?key=) is never accepted.
- The registry stores only SHA-256 hashes (`access_tokens`, `link_codes`, `sessions`, each with an
  expiry). Comparisons are constant time. A real farm with no live token, code or session is never served.
- An unknown farm, a missing or wrong secret, an expired one and a used code all answer the same 404,
  so farm ids cannot be probed.
- Without the farm's own credential, consent decides what a response may hold: the location only when
  consent_tier is 3 and location_public is true; measured fields only when consent_tier is 3.

Commands (each secret is printed once; only its hash is stored):
  python -m server.access token F-01 [--days 180] [--keep-old]   a farm token; rotates by default
  python -m server.access link F-01 [--hours 24]                 the owner's private link
"""

from __future__ import annotations

import argparse
import fcntl
import hashlib
import hmac
import json
import logging
import re
import secrets
import sys
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException

from engine import farms

TOKEN_HEADER = "X-Saqi-Farm-Key"
COOKIE_PREFIX = "saqi_farm_"
UAE = timezone(timedelta(hours=4))
TOKEN_DAYS = 180
LINK_HOURS = 24
SESSION_DAYS = 30
WITHHELD = "withheld: shown only to the farm's owner (consent tier below 3)"
LOCATION_KEYS = ("point_sent", "grid_point_used", "location", "cells", "lon", "lat", "coordinates")
MEASURED_WORKING_KEYS = ("flows_l_per_min", "ecw_ds_per_m", "area_per_palm_m2", "reading_date", "reading_age_days")


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def cookie_name(farm_id: str) -> str:
    return COOKIE_PREFIX + farm_id.replace("-", "")


def not_found(farm_id: str) -> HTTPException:
    return HTTPException(404, f"no farm {farm_id}")


def _now(now: datetime | None) -> datetime:
    return now or datetime.now(UAE)


def _live(entries, now: datetime) -> list[dict]:
    out = []
    for e in entries or []:
        try:
            exp = datetime.fromisoformat(e["expires"])
        except (KeyError, TypeError, ValueError):
            continue
        if exp > now and not e.get("used") and isinstance(e.get("sha256"), str) and len(e["sha256"]) == 64:
            out.append(e)
    return out


def _match(secret: str | None, entries: list[dict]) -> dict | None:
    """Constant-time comparison against every live entry (all are compared, the first match is kept)."""
    if not secret:
        return None
    h = hash_token(secret)
    hit = None
    for e in entries:
        if hmac.compare_digest(h, e["sha256"]) and hit is None:
            hit = e
    return hit


def _load(farm_id: str) -> dict:
    try:
        return farms.load_farm(farm_id)
    except (farms.FarmNotFound, farms.FarmProfileError, ValueError):
        raise not_found(farm_id) from None


def _is_public(profile: dict) -> bool:
    return profile.get("stand_in") is True and profile.get("fixture") is True


def authorise(farm_id: str, token: str | None = None, session: str | None = None,
              now: datetime | None = None) -> tuple[dict, str]:
    """(profile, access): 'public stand-in', 'farm token' or 'owner session'. Raises the one 404."""
    profile = _load(farm_id)
    if _is_public(profile):
        return profile, "public stand-in"
    t = _now(now)
    if _match(token, _live(profile.get("access_tokens"), t)):
        return profile, "farm token"
    if _match(session, _live(profile.get("sessions"), t)):
        return profile, "owner session"
    raise not_found(farm_id)


def _private_path(farm_id: str):
    path = farms.private_dir() / f"{farm_id}.json"
    if not path.is_file():
        raise ValueError(f"{farm_id} is not in the private registry")
    return path


def _update(farm_id: str, change) -> dict:
    """Read, change and write one private profile as a single step: an exclusive lock on a sidecar file is
    held across the whole read-modify-write, so two requests can never both act on the same old state."""
    path = _private_path(farm_id)
    lock_path = path.with_suffix(".json.lock")
    with open(lock_path, "a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        try:
            profile = json.loads(path.read_text(encoding="utf-8"))
            if profile.get("stand_in"):
                raise ValueError("a stand-in farm is public and takes no secret")
            change(profile)
            tmp = path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(profile, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            tmp.replace(path)
        finally:
            fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
    return profile


def _entry(secret: str, now: datetime, life: timedelta, label: str) -> dict:
    return {"sha256": hash_token(secret), "issued": now.isoformat(timespec="seconds"),
            "expires": (now + life).isoformat(timespec="seconds"), "label": label}


def issue_token(farm_id: str, days: int = TOKEN_DAYS, rotate: bool = True, now: datetime | None = None) -> str:
    """A farm token for the header. With rotate (the default) every older token stops working."""
    t, token = _now(now), secrets.token_urlsafe(32)

    def change(p):
        old = [] if rotate else _live(p.get("access_tokens"), t)
        p["access_tokens"] = old + [_entry(token, t, timedelta(days=days), "farm token")]
        p.pop("access_token_sha256", None)
    _update(farm_id, change)
    return token


def issue_link_code(farm_id: str, hours: int = LINK_HOURS, now: datetime | None = None) -> str:
    """A single-use code for the owner's private link /card/<farm>?code=<code>."""
    t, code = _now(now), secrets.token_urlsafe(24)

    def change(p):
        p["link_codes"] = _live(p.get("link_codes"), t) + [_entry(code, t, timedelta(hours=hours), "link code")]
    _update(farm_id, change)
    return code


def redeem_link_code(farm_id: str, code: str | None, now: datetime | None = None) -> str:
    """Spend a link code and open a browser session, as one locked step. Returns the session secret for the
    cookie. A wrong, expired or already used code (including one spent a moment ago by a request running
    at the same time) raises the one 404."""
    profile = _load(farm_id)
    if _is_public(profile) or not code:
        raise not_found(farm_id)
    t = _now(now)
    session = secrets.token_urlsafe(32)

    def check_and_spend(p):
        # Re-found under the lock: the check and the spend can never be split by another request.
        hit = _match(code, _live(p.get("link_codes"), t))
        if hit is None:
            raise not_found(farm_id)
        hit["used"] = t.isoformat(timespec="seconds")
        p["sessions"] = _live(p.get("sessions"), t) + [_entry(session, t, timedelta(days=SESSION_DAYS), "browser")]
    try:
        _update(farm_id, check_and_spend)
    except ValueError:
        raise not_found(farm_id) from None
    return session


def cookie_args(farm_id: str, session: str) -> dict:
    return {"key": cookie_name(farm_id), "value": session, "max_age": SESSION_DAYS * 86400, "path": "/",
            "httponly": True, "secure": True, "samesite": "strict"}


def may_show(profile: dict, access: str) -> tuple[bool, bool]:
    """(show_location, show_measured) for this caller."""
    if access in ("farm token", "owner session"):
        return True, True
    tier = profile.get("consent_tier")
    loc_public = bool((profile.get("location") or {}).get("location_public"))
    return tier == 3 and loc_public, tier == 3


def _strip(obj, show_location: bool, show_measured: bool):
    if isinstance(obj, dict):
        if not show_measured and obj.get("kind") == "measured" and "value" in obj:
            return {**{k: v for k, v in obj.items() if k not in ("value", "why_missing")},
                    "value": None, "why_missing": WITHHELD, "source": WITHHELD}
        out = {}
        for k, v in obj.items():
            if not show_location and k in LOCATION_KEYS:
                continue
            if not show_measured and k in MEASURED_WORKING_KEYS:
                out[k] = WITHHELD
                continue
            if not show_measured and k == "current_run_minutes" and not isinstance(v, dict):
                out[k] = None
                continue
            out[k] = _strip(v, show_location, show_measured)
        return out
    if isinstance(obj, list):
        return [_strip(v, show_location, show_measured) for v in obj]
    return obj


def redact(doc: dict, profile: dict, access: str) -> dict:
    show_location, show_measured = may_show(profile, access)
    return _strip(doc, show_location, show_measured)


# ---------------------------------------------------------------- access logs never hold a secret

_SECRET_PARAM = re.compile(r"(?i)\b(key|code|token)=[^&\s\"']*")


def scrub(text: str) -> str:
    return _SECRET_PARAM.sub(lambda m: f"{m.group(1)}=[removed]", text)


class ScrubSecrets(logging.Filter):
    """Removes key=, code= and token= values from log lines (uvicorn's access log puts the path in args)."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple):
            record.args = tuple(scrub(a) if isinstance(a, str) else a for a in record.args)
        elif isinstance(record.args, dict):
            record.args = {k: scrub(v) if isinstance(v, str) else v for k, v in record.args.items()}
        if isinstance(record.msg, str):
            record.msg = scrub(record.msg)
        return True


def install_log_filter() -> None:
    for name in ("uvicorn.access", "uvicorn.error", "uvicorn", "fastapi"):
        lg = logging.getLogger(name)
        if not any(isinstance(f, ScrubSecrets) for f in lg.filters):
            lg.addFilter(ScrubSecrets())


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m server.access")
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("token")
    t.add_argument("farm")
    t.add_argument("--days", type=int, default=TOKEN_DAYS)
    t.add_argument("--keep-old", action="store_true", help="do not revoke the farm's older tokens")
    lk = sub.add_parser("link")
    lk.add_argument("farm")
    lk.add_argument("--hours", type=int, default=LINK_HOURS)
    a = ap.parse_args(argv)
    if a.cmd == "token":
        token = issue_token(a.farm, days=a.days, rotate=not a.keep_old)
        print(f"Farm token for {a.farm}, valid {a.days} days (shown once; only its hash is stored).")
        print(f"Send it only as the header {TOKEN_HEADER}, never in a URL:")
        print(token)
    else:
        code = issue_link_code(a.farm, hours=a.hours)
        print(f"Private link for the owner of {a.farm}: works once, within {a.hours} hours.")
        print(f"/card/{a.farm}?code={code}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
