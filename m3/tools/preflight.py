"""Preflight for a tester call on the working Saqi phone line. Reads only; places no call, changes nothing.

  python3 m3/tools/preflight.py
  python3 m3/tools/preflight.py --base-url https://<service>

Checks, in order:
  KEYS     ELEVENLABS_API_KEY and ELEVENLABS_PHONE_NUMBER_ID are set (values never printed)
  AGENT    the agent in phone/agent-id.json exists in ElevenLabs
  NUMBER   the phone number exists in ElevenLabs and is assigned to that agent
  TOOL     the deployed get_morning_line answers for stand-in farm F-00 with run minutes
  TWILIO   (only if TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN are set) account active, balance shown
Keys come from the environment or the env file phone/el.py reads (SAQI_PHONE_ENV).
Last line: "PREFLIGHT OK" or "PREFLIGHT FAIL <checks>". Python standard library only.
"""

from __future__ import annotations

import argparse
import base64
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phone"))
import el  # noqa: E402  (phone/el.py: reads keys, never prints them)

DEFAULT_BASE = "https://saqi-web-3vbnfaojgq-ww.a.run.app"
ID_FILE = ROOT / "phone" / "agent-id.json"


def get_json(url: str, headers: dict | None = None, timeout: float = 30.0) -> dict:
    req = urllib.request.Request(url, headers={"accept": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read() or b"{}")


def check_keys() -> str | None:
    missing = [n for n in ("ELEVENLABS_API_KEY", "ELEVENLABS_PHONE_NUMBER_ID") if not el.cfg(n)]
    return f"missing {', '.join(missing)}" if missing else None


def agent_id() -> str:
    if not ID_FILE.is_file():
        raise RuntimeError("phone/agent-id.json not found: run python3 phone/sync.py once on this machine")
    return json.loads(ID_FILE.read_text(encoding="utf-8"))["agent_id"]


def check_agent(aid: str) -> str | None:
    got = el.request("GET", f"/v1/convai/agents/{aid}")
    print(f"  agent: {got.get('name', '?')}")
    return None


def check_number(aid: str) -> str | None:
    pid = el.cfg("ELEVENLABS_PHONE_NUMBER_ID")
    got = el.request("GET", f"/v1/convai/phone-numbers/{pid}")
    assigned = (got.get("assigned_agent") or {}).get("agent_id")
    print(f"  number: provider {got.get('provider', '?')}, label {got.get('label', '?')}")
    if assigned != aid:
        return "number not assigned to the Saqi phone agent (run python3 phone/sync.py)"
    return None


def check_tool(base: str) -> str | None:
    got = get_json(f"{base.rstrip('/')}/api/agent/tools/get_morning_line?farm=F-00&lang=en", timeout=45)
    text = json.dumps(got)
    if got.get("ok") is False or "run_minutes" not in text:
        return "get_morning_line answered without run minutes"
    print("  tool: get_morning_line answered for F-00")
    return None


def check_twilio() -> str | None:
    sid = el.cfg("TWILIO_ACCOUNT_SID") or el.cfg("TWILIO_LIVE_ACCOUNT_SID")
    tok = el.cfg("TWILIO_AUTH_TOKEN") or el.cfg("TWILIO_LIVE_AUTH_TOKEN")
    if not (sid and tok):
        print("  twilio: skipped (no Twilio keys set; the call still goes through ElevenLabs)")
        return None
    auth = {"authorization": "Basic " + base64.b64encode(f"{sid}:{tok}".encode()).decode()}
    api = f"https://api.twilio.com/2010-04-01/Accounts/{sid}"
    acct = get_json(f"{api}.json", auth)
    bal = get_json(f"{api}/Balance.json", auth)
    print(f"  twilio: account {acct.get('status')}, type {acct.get('type')}, balance {bal.get('balance')} {bal.get('currency')}")
    if acct.get("status") != "active":
        return f"Twilio account is {acct.get('status')}"
    if acct.get("type") == "Trial":
        print("  twilio: trial account, so it can call verified numbers only")
    return None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base-url", default=el.cfg("SAQI_BASE_URL") or DEFAULT_BASE)
    args = ap.parse_args(argv)
    failed: list[str] = []

    def run(name: str, fn, *a) -> None:
        try:
            why = fn(*a)
        except (el.ElevenLabsError, urllib.error.URLError, RuntimeError, KeyError, ValueError) as exc:
            why = str(exc)[:200]
        print(f"{name}: {'ok' if not why else 'FAIL ' + why}")
        if why:
            failed.append(name)

    run("KEYS", check_keys)
    if "KEYS" not in failed:
        try:
            aid = agent_id()
        except RuntimeError as exc:
            print(f"AGENT: FAIL {exc}")
            failed.append("AGENT")
        else:
            run("AGENT", check_agent, aid)
            run("NUMBER", check_number, aid)
    run("TOOL", check_tool, args.base_url)
    run("TWILIO", check_twilio)
    print("PREFLIGHT OK" if not failed else f"PREFLIGHT FAIL {' '.join(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
