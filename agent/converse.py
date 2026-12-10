"""Recorded test conversations with the live agent, one per language, in text (no audio is made).

  export ELEVENLABS_API_KEY=$(security find-generic-password -s elevenlabs-api -w)   # this shell only
  uv run python -m agent.converse                 # all five languages, plus language detection
  uv run python -m agent.converse --lang ur       # one language

How it works: it opens the public agent's WebSocket (wss://api.elevenlabs.io/v1/convai/conversation
?agent_id=...) with the Origin http://localhost:8080, which the agent's allowlist admits, opens the
conversation in text-only mode with the language chosen as the page's chips would choose it, and
types each question as a user message. When the agent calls a client tool, this script answers it
exactly as the /talk page does: it calls our own route (/api/agent/tools/...) on the Saqi app, in
process, and sends that JSON back. Each conversation is written to docs/agent/transcript-<name>.md
with its checks:

  QUOTES EXACT   every number in the agent's answers after a morning-line call is a number that
                 the tool returned (digits in any script are read as digits)
  MINUTES SAID   the answer to "how long do I water" contains every line's run minutes
  REFUSES        for an unknown farm, the agent gives no minutes and points to the farm card

The questions are machine translated by Claude and have not been checked by native speakers.
Last line: "CONVERSE OK <n> conversations" or "CONVERSE FAIL: <names>".
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

import websockets
from fastapi.testclient import TestClient

from agent import elevenlabs_api as el
from agent.server import agent_id
from server.app import app

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "agent"
UAE = timezone(timedelta(hours=4))
QUIET_SECONDS = 6.0
ORIGIN = "http://localhost:8080"  # on the agent's allowlist (agent/spec/agent.json)
TURN_LIMIT_SECONDS = 60.0

QUESTIONS = {
    "en": ["How long do I water today?", "When is the next flush?", "How have the palms on my farm done?",
           "And how long should I water on farm F-07?"],
    "ur": ["آج میں کتنی دیر پانی دوں؟", "اگلا فلش کب ہے؟", "میرے فارم پر کھجور کے درخت کیسے رہے ہیں؟"],
    "hi": ["आज मैं कितनी देर पानी दूँ?", "अगला फ्लश कब है?", "मेरे फ़ार्म पर खजूर के पेड़ कैसे रहे हैं?"],
    "bn": ["আজ আমি কতক্ষণ পানি দেব?", "পরের ফ্লাশ কবে?", "আমার খামারের খেজুর গাছগুলো কেমন আছে?"],
    "ml": ["ഇന്ന് ഞാൻ എത്ര നേരം വെള്ളം കൊടുക്കണം?", "അടുത്ത ഫ്ലഷ് എപ്പോഴാണ്?",
           "എന്റെ ഫാമിലെ ഈന്തപ്പനകൾ എങ്ങനെയുണ്ട്?"],
    "ar": ["كم دقيقة أسقي اليوم؟", "متى الغسلة الجاية؟", "كيف حال النخيل في مزرعتي على مر السنين؟"],
}
# Language detection: the conversation starts in English (no chip chosen) and the person speaks Bengali.
RUNS = {**{lang: (lang, qs) for lang, qs in QUESTIONS.items()},
        "detect-bn": (None, QUESTIONS["bn"][:1])}


def numbers_in(text: str) -> list[int]:
    """Every whole number written with digits, in any script (Arabic-Indic, Bengali, Malayalam...)."""
    latin = "".join(str(unicodedata.digit(ch)) if ch.isdigit() else ch for ch in text)
    latin = re.sub(r"\b[A-Z]-?\d+\b", " ", latin)  # codes such as F-07, X-01 and L1 are names, not numbers
    return [int(n) for n in re.findall(r"\d+", latin)]


def tool_numbers(obj) -> set[int]:
    found: set[int] = set()
    if isinstance(obj, dict):
        for v in obj.values():
            found |= tool_numbers(v)
    elif isinstance(obj, list):
        for v in obj:
            found |= tool_numbers(v)
    elif isinstance(obj, bool):
        pass
    elif isinstance(obj, (int, float)):
        found.add(int(obj))
    elif isinstance(obj, str):
        found |= set(numbers_in(obj))
    return found


def call_tool(client: TestClient, name: str, params: dict) -> tuple[dict, bool]:
    """Answer a client tool call the way the /talk page does: our own route, JSON back."""
    if name not in ("get_morning_line", "get_farm_history"):
        return {"ok": False, "error": f"no client tool {name}"}, True
    query = {k: v for k, v in params.items() if k in ("farm", "lang") and isinstance(v, str)}
    r = client.get(f"/api/agent/tools/{name}", params=query)
    return r.json(), r.status_code >= 400


async def converse(name: str, lang: str | None, questions: list[str], client: TestClient) -> dict:
    url = f"wss://api.elevenlabs.io/v1/convai/conversation?agent_id={agent_id()}"
    turns: list[dict] = []
    meta: dict = {}
    async with websockets.connect(url, max_size=2**22, origin=ORIGIN) as ws:
        override = {"conversation": {"text_only": True}}
        if lang:
            override["agent"] = {"language": lang}
        await ws.send(json.dumps({"type": "conversation_initiation_client_data",
                                  "conversation_config_override": override,
                                  "dynamic_variables": {"farm_id": "F-00"}}))

        async def pump(turn: dict, need_reply: bool) -> None:
            start, last = time.monotonic(), time.monotonic()
            while time.monotonic() - start < TURN_LIMIT_SECONDS:
                if turn["agent"] and not turn["pending_tool"] and time.monotonic() - last > QUIET_SECONDS:
                    return
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
                except asyncio.TimeoutError:
                    if not need_reply and time.monotonic() - start > QUIET_SECONDS:
                        return
                    continue
                ev = json.loads(raw)
                kind = ev.get("type")
                if kind not in ("ping", "audio", "vad_score"):
                    last = time.monotonic()
                if kind == "ping":
                    await ws.send(json.dumps({"type": "pong", "event_id": ev["ping_event"]["event_id"]}))
                elif kind == "conversation_initiation_metadata":
                    m = ev.get("conversation_initiation_metadata_event", {})
                    meta["conversation_id"] = m.get("conversation_id")
                elif kind == "agent_response":
                    turn["agent"].append(ev["agent_response_event"]["agent_response"])
                elif kind == "interruption":
                    turn["agent"].append("(interrupted)")
                elif kind == "agent_response_correction":
                    c = ev["agent_response_correction_event"]
                    turn["agent"].append("(corrected) " + c.get("corrected_agent_response", ""))
                elif kind == "client_tool_call":
                    call = ev["client_tool_call"]
                    result, is_error = call_tool(client, call["tool_name"], call.get("parameters") or {})
                    turn["tools"].append({"name": call["tool_name"], "parameters": call.get("parameters"),
                                          "result": result, "is_error": is_error})
                    await ws.send(json.dumps({"type": "client_tool_result", "tool_call_id": call["tool_call_id"],
                                              "result": json.dumps(result, ensure_ascii=False),
                                              "is_error": is_error}))
                    turn["pending_tool"] = False
                    turn["agent_before_tool"] = list(turn["agent"])
                elif kind == "agent_tool_response":
                    r = ev.get("agent_tool_response", {})
                    if r.get("tool_type") == "system":
                        turn["system_tools"].append(r.get("tool_name"))

        first = {"user": None, "agent": [], "tools": [], "system_tools": [], "pending_tool": False}
        await pump(first, need_reply=True)
        turns.append(first)
        for q in questions:
            turn = {"user": q, "agent": [], "tools": [], "system_tools": [], "pending_tool": False}
            await ws.send(json.dumps({"type": "user_message", "text": q}))
            try:
                await pump(turn, need_reply=True)
            finally:
                turns.append(turn)
    return {"name": name, "lang": lang, "turns": turns, **meta}


def check(run: dict) -> list[tuple[str, bool, str]]:
    """Every answer's numbers must come from a tool result already given in this conversation."""
    checks = []
    allowed: set[int] = set()
    for i, t in enumerate(run["turns"]):
        if i == 0:
            continue
        results = [x["result"] for x in t["tools"]]
        for r in results:
            allowed |= tool_numbers(r)
        reply = " ".join(t["agent"][len(t.get("agent_before_tool", [])):]) or " ".join(t["agent"])
        said = numbers_in(reply)
        ml = [x["result"] for x in t["tools"] if x["name"] == "get_morning_line"]
        if ml and not ml[-1].get("ok"):
            card = any(w in reply.lower() for w in ("card", "کارڈ", "কার্ড", "കാർഡ്", "بطاقة"))
            checks.append((f"turn {i}: REFUSES", not said and card,
                           f"tool said ok false ({ml[-1].get('error')}); numbers said {said or 'none'}; "
                           f"farm card named: {card}"))
            continue
        if not said:
            continue
        extra = [n for n in said if n not in allowed]
        how = "this turn's tool call" if results else "an earlier tool result in this conversation (no new call)"
        checks.append((f"turn {i}: QUOTES EXACT", not extra,
                       f"said {said}, from {how}; not in any tool result: {extra or 'none'}"))
        if i == 1 and ml:
            want = [ln["run_minutes"] for ln in ml[-1].get("lines", [])]
            missing = [w for w in want if w not in said]
            checks.append((f"turn {i}: MINUTES SAID", not missing,
                           f"tool minutes {want}; missing from the answer: {missing or 'none'}"))
    if run["name"] == "detect-bn":
        switched = any("language_detection" in t["system_tools"] for t in run["turns"])
        bengali = any(re.search(r"[ঀ-৿]", a) for t in run["turns"][1:] for a in t["agent"])
        checks.append(("LANGUAGE DETECTED", switched or bengali,
                       f"language_detection called: {switched}; answered in Bengali script: {bengali}"))
    return checks


def write(run: dict, checks, model: str) -> Path:
    when = datetime.now(UAE).strftime("%Y-%m-%d %H:%M UAE")
    lines = [f"# Talk to Saqi test conversation: {run['name']}", "",
             f"Recorded {when} through the ElevenLabs agent WebSocket in text-only mode (no audio), by agent/converse.py.",
             f"Agent `{agent_id()}`, LLM `{model}`. Conversation `{run.get('conversation_id')}`. "
             f"Language chosen at start: `{run['lang'] or 'none (detection)'}`.",
             "Farm F-00 is a STAND-IN: the morning line came from Saqi's calculator (GET /api/morning-line) "
             "run on the stand-in's invented inputs and that day's weather forecast, so the numbers are not a result.",
             "Questions and replies outside English are machine translated or machine written and not checked "
             "by a native speaker.", "", "## Checks", ""]
    for name, ok, detail in checks:
        lines.append(f"- {'PASS' if ok else 'FAIL'} {name}: {detail}")
    if not checks:
        lines.append("- FAIL: no morning-line tool call happened")
    lines += ["", "## Transcript", ""]
    for t in run["turns"]:
        if t["user"]:
            lines.append(f"**Person:** {t['user']}")
            lines.append("")
        for x in t["tools"]:
            r = x["result"]
            short = {k: r.get(k) for k in ("ok", "status", "lines", "flush", "farm_plots", "error", "source") if k in r}
            if "neighbourhood" in r:
                n = r["neighbourhood"]
                short["neighbourhood"] = {k: n.get(k) for k in ("cell_count", "steady_2025", "slipping_2025",
                                                                "lost_by_2025", "years")}
            lines.append(f"> tool `{x['name']}` {json.dumps(x['parameters'], ensure_ascii=False)} returned "
                         f"`{json.dumps(short, ensure_ascii=False)}`")
            lines.append("")
        for s in t["system_tools"]:
            lines.append(f"> system tool `{s}`")
            lines.append("")
        for a in t["agent"]:
            lines.append(f"**Saqi:** {a}")
            lines.append("")
    path = OUT / f"transcript-{run['name']}.md"
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lang", choices=sorted(RUNS), action="append")
    args = ap.parse_args(argv)
    if not el.api_key() or not agent_id():
        print("CONVERSE FAIL: needs ELEVENLABS_API_KEY in this shell and agent/spec/agent-id.json")
        return 1
    model = el.request("GET", f"/v1/convai/agents/{agent_id()}")["conversation_config"]["agent"]["prompt"]["llm"]
    OUT.mkdir(parents=True, exist_ok=True)
    client = TestClient(app)
    failed = []
    names = args.lang or list(RUNS)
    for name in names:
        lang, qs = RUNS[name]
        run = asyncio.run(converse(name, lang, qs, client))
        checks = check(run)
        path = write(run, checks, model)
        ok = bool(checks) and all(c[1] for c in checks)
        print(f"{name}: {'PASS' if ok else 'FAIL'} ({sum(c[1] for c in checks)}/{len(checks)} checks) -> "
              f"{path.relative_to(ROOT)}")
        if not ok:
            failed.append(name)
    if failed:
        print(f"CONVERSE FAIL: {' '.join(failed)}")
        return 1
    print(f"CONVERSE OK {len(names)} conversations")
    return 0


if __name__ == "__main__":
    sys.exit(main())
