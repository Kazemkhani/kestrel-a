"""Create or update the Talk to Saqi agent from agent/spec/, idempotently.

  export ELEVENLABS_API_KEY=$(security find-generic-password -s elevenlabs-api -w)   # this shell only
  uv run python -m agent.sync                    # client tools (the /talk page answers them)
  uv run python -m agent.sync --dry-run          # print the body it would send, touch nothing
  uv run python -m agent.sync --tools webhook --base-url https://<deployed service>
                                                 # server tools: ElevenLabs calls our routes

What it does, in order, every time:
1. For each tool in agent/spec/tools/<name>.<kind>.json: find the workspace tool with that name and
   type (the id in agent/spec/agent-id.json first, then a search by name); update it, or create it.
2. Build the agent body from agent/spec/agent.json: notes (keys starting with _) are dropped,
   "@prompt.md" becomes agent/spec/prompt.md, "@tool:<name>" becomes that tool's id.
3. Find the agent (agent-id.json, then a search by exact name); PATCH it, or create it.
4. Write agent/spec/agent-id.json: the agent id and tool ids (ids are not secrets).

Running it twice changes nothing the second time except the same PATCH. Last line:
"SYNC OK agent=<id> tools=<kind>" or "SYNC FAIL: <reason>".
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agent import elevenlabs_api as el

SPEC = Path(__file__).resolve().parent / "spec"
ID_FILE = SPEC / "agent-id.json"
TOOL_NAMES = ("get_morning_line", "get_farm_history")


def strip_notes(x):
    if isinstance(x, dict):
        return {k: strip_notes(v) for k, v in x.items() if not k.startswith("_")}
    if isinstance(x, list):
        return [strip_notes(v) for v in x]
    return x


def load_ids() -> dict:
    return json.loads(ID_FILE.read_text(encoding="utf-8")) if ID_FILE.is_file() else {}


def tool_config(name: str, kind: str, base_url: str | None) -> dict:
    cfg = json.loads((SPEC / "tools" / f"{name}.{kind}.json").read_text(encoding="utf-8"))
    if kind == "webhook":
        if not base_url or not base_url.startswith("https://"):
            raise SystemExit("SYNC FAIL: webhook tools need --base-url https://<deployed service>")
        cfg["api_schema"]["url"] = cfg["api_schema"]["url"].replace("{BASE_URL}", base_url.rstrip("/"))
    return strip_notes(cfg)


def find_tool(name: str, kind: str, known_id: str | None) -> str | None:
    if known_id:
        try:
            got = el.request("GET", f"/v1/convai/tools/{known_id}")
            cfg = got.get("tool_config", {})
            if cfg.get("name") == name and cfg.get("type") == kind:
                return known_id
        except el.ElevenLabsError as exc:
            if exc.status != 404:
                raise
    page = el.request("GET", "/v1/convai/tools", params={"search": name, "page_size": 100})
    for t in page.get("tools", []):
        cfg = t.get("tool_config", {})
        if cfg.get("name") == name and cfg.get("type") == kind:
            return t["id"]
    return None


def upsert_tool(name: str, kind: str, base_url: str | None, known_id: str | None) -> str:
    body = {"tool_config": tool_config(name, kind, base_url)}
    tid = find_tool(name, kind, known_id)
    if tid:
        el.request("PATCH", f"/v1/convai/tools/{tid}", json=body)
        print(f"tool {name} ({kind}): updated {tid}")
        return tid
    tid = el.request("POST", "/v1/convai/tools", json=body)["id"]
    print(f"tool {name} ({kind}): created {tid}")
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


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--tools", choices=("client", "webhook"), default="client")
    ap.add_argument("--base-url", help="the deployed service, for --tools webhook")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    if args.dry_run:
        body = agent_body({n: f"<id of {n}>" for n in TOOL_NAMES})
        tools = {n: tool_config(n, args.tools, args.base_url or "https://example.invalid") for n in TOOL_NAMES}
        print(json.dumps({"agent": body, "tools": tools}, indent=2, ensure_ascii=False))
        print("SYNC DRY RUN: nothing sent")
        return 0
    if not el.api_key():
        print(f"SYNC FAIL: {el.KEY_ENV} is not set in this shell")
        return 1
    ids = load_ids()
    try:
        known = ids.get("tools", {}).get(args.tools, {})
        tool_ids = {n: upsert_tool(n, args.tools, args.base_url, known.get(n)) for n in TOOL_NAMES}
        body = agent_body(tool_ids)
        aid = find_agent(body["name"], ids.get("agent_id"))
        if aid:
            el.request("PATCH", f"/v1/convai/agents/{aid}", json=body)
            print(f"agent {body['name']}: updated {aid}")
        else:
            aid = el.request("POST", "/v1/convai/agents/create", json=body)["agent_id"]
            print(f"agent {body['name']}: created {aid}")
    except el.ElevenLabsError as exc:
        print(f"SYNC FAIL: {exc}")
        return 1
    ids["agent_id"] = aid
    ids["agent_name"] = body["name"]
    ids.setdefault("tools", {})[args.tools] = tool_ids
    ids["tools_in_use"] = args.tools
    ids["_note"] = "Ids are not secrets. Written by agent/sync.py."
    ID_FILE.write_text(json.dumps(ids, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"SYNC OK agent={aid} tools={args.tools}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
