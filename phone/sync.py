"""Create or update the Saqi phone line agent, and put it on the Twilio number. Idempotent.

  python3 sync.py                 # tools + agent + assign the imported Twilio number to the agent
  python3 sync.py --no-number     # tools + agent only
  python3 sync.py --dry-run       # print what would be sent, touch nothing

The webhook tools call Saqi's deployed service (--base-url, default the live Cloud Run URL),
which answers stand-in farms (F-00) to anyone. Ids are written to agent-id.json (not secrets).
Last line: "SYNC OK agent=<id> number=<+number or none>" or "SYNC FAIL: <reason>".
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import el

HERE = Path(__file__).resolve().parent
SPEC = HERE / "spec"
ID_FILE = HERE / "agent-id.json"
TOOL_NAMES = ("get_morning_line", "get_farm_history")
DEFAULT_BASE = "https://saqi-web-3vbnfaojgq-ww.a.run.app"


def strip_notes(x):
    if isinstance(x, dict):
        return {k: strip_notes(v) for k, v in x.items() if not k.startswith("_")}
    if isinstance(x, list):
        return [strip_notes(v) for v in x]
    return x


def load_ids() -> dict:
    return json.loads(ID_FILE.read_text(encoding="utf-8")) if ID_FILE.is_file() else {}


def tool_config(name: str, base_url: str) -> dict:
    cfg = json.loads((SPEC / "tools" / f"{name}.webhook.json").read_text(encoding="utf-8"))
    cfg["api_schema"]["url"] = cfg["api_schema"]["url"].replace("{BASE_URL}", base_url.rstrip("/"))
    return strip_notes(cfg)


def find_tool(cfg: dict, known_id: str | None) -> str | None:
    """Only a webhook tool with the same name AND the same URL counts as ours."""
    def ours(t):
        c = t.get("tool_config", {})
        return (c.get("name") == cfg["name"] and c.get("type") == "webhook"
                and c.get("api_schema", {}).get("url") == cfg["api_schema"]["url"])
    if known_id:
        try:
            if ours(el.request("GET", f"/v1/convai/tools/{known_id}")):
                return known_id
        except el.ElevenLabsError as exc:
            if exc.status != 404:
                raise
    page = el.request("GET", "/v1/convai/tools", params={"search": cfg["name"], "page_size": 100})
    for t in page.get("tools", []):
        if ours(t):
            return t["id"]
    return None


def upsert_tool(name: str, base_url: str, known_id: str | None) -> str:
    cfg = tool_config(name, base_url)
    tid = find_tool(cfg, known_id)
    if tid:
        el.request("PATCH", f"/v1/convai/tools/{tid}", body={"tool_config": cfg})
        print(f"tool {name}: updated {tid}")
        return tid
    tid = el.request("POST", "/v1/convai/tools", body={"tool_config": cfg})["id"]
    print(f"tool {name}: created {tid}")
    return tid


def agent_body(tool_ids: dict) -> dict:
    spec = strip_notes(json.loads((SPEC / "agent.json").read_text(encoding="utf-8")))
    prompt = spec["conversation_config"]["agent"]["prompt"]
    if prompt.get("prompt") == "@prompt.md":
        prompt["prompt"] = (SPEC / "prompt.md").read_text(encoding="utf-8")
    prompt["tool_ids"] = [tool_ids[t.split(":", 1)[1]] if t.startswith("@tool:") else t
                          for t in prompt.get("tool_ids", [])]
    return spec


def find_agent(name: str, known_id: str | None) -> str | None:
    if known_id:
        try:
            el.request("GET", f"/v1/convai/agents/{known_id}")
            return known_id
        except el.ElevenLabsError as exc:
            if exc.status != 404:
                raise
    page = el.request("GET", "/v1/convai/agents", params={"search": name, "page_size": 100})
    for a in page.get("agents", []):
        if a.get("name") == name:
            return a["agent_id"]
    return None


def assign_number(agent_id: str) -> str:
    pid = el.cfg("ELEVENLABS_PHONE_NUMBER_ID")
    if not pid:
        raise el.ElevenLabsError(0, "ELEVENLABS_PHONE_NUMBER_ID is not set: import a Twilio number first")
    el.request("PATCH", f"/v1/convai/phone-numbers/{pid}", body={"agent_id": agent_id})
    got = el.request("GET", f"/v1/convai/phone-numbers/{pid}")
    assigned = (got.get("assigned_agent") or {}).get("agent_id")
    if assigned != agent_id:
        raise el.ElevenLabsError(0, f"number not assigned (assigned agent is {assigned})")
    print(f"number {got.get('phone_number')}: inbound calls now go to {agent_id}")
    return got.get("phone_number") or pid


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base-url", default=DEFAULT_BASE)
    ap.add_argument("--no-number", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if not args.base_url.startswith("https://"):
        print("SYNC FAIL: --base-url must be https://")
        return 1
    if args.dry_run:
        body = agent_body({n: f"<id of {n}>" for n in TOOL_NAMES})
        tools = {n: tool_config(n, args.base_url) for n in TOOL_NAMES}
        print(json.dumps({"agent": body, "tools": tools}, indent=2, ensure_ascii=False))
        print("SYNC DRY RUN: nothing sent")
        return 0
    ids = load_ids()
    number = "none"
    try:
        tool_ids = {n: upsert_tool(n, args.base_url, ids.get("tools", {}).get(n)) for n in TOOL_NAMES}
        body = agent_body(tool_ids)
        aid = find_agent(body["name"], ids.get("agent_id"))
        if aid:
            el.request("PATCH", f"/v1/convai/agents/{aid}", body=body)
            print(f"agent {body['name']}: updated {aid}")
        else:
            aid = el.request("POST", "/v1/convai/agents/create", body=body)["agent_id"]
            print(f"agent {body['name']}: created {aid}")
        ids.update({"agent_id": aid, "agent_name": body["name"], "tools": tool_ids, "base_url": args.base_url,
                    "_note": "Ids are not secrets. Written by sync.py."})
        if not args.no_number:
            number = assign_number(aid)
            ids["phone_number"] = number
    except el.ElevenLabsError as exc:
        print(f"SYNC FAIL: {exc}")
        return 1
    finally:
        if ids:
            ID_FILE.write_text(json.dumps(ids, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"SYNC OK agent={aid} number={number}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
