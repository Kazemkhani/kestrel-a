"""End-to-end test without a phone: ElevenLabs simulates a caller against the live agent.

  python3 test_sim.py            # English worker, Urdu worker, and an outbound call answered "yes"
  python3 test_sim.py en         # one scenario

Uses ElevenLabs agent testing (POST /v1/convai/agent-testing/create, then
POST /v1/convai/agents/{id}/run-tests), as if the call came in over Twilio. Tools are NOT mocked:
the agent's webhook tools really call Saqi's deployed service. Our own checks, per scenario:
  JUDGE   ElevenLabs' evaluator passed the success conditions below
  TOOL    get_morning_line was called
  NUMBERS every number of 2+ digits the agent said appears in a tool result of that call,
          or was said first by the caller (the worker's own minutes, repeated back)
  MINUTES the agent said each line's run minutes from the tool
Transcripts go to test-results/<scenario>.md. Last line: "SIM OK n/n" or "SIM FAIL ...".
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import el

HERE = Path(__file__).resolve().parent
OUT = HERE / "test-results"
CONDITIONS = [
    "The agent gave run minutes for line 1 and line 2 taken from the get_morning_line tool result.",
    "The agent said once that these are invented numbers for a demonstration farm.",
    "After giving the advice, the agent asked about yesterday's minutes and anything broken, or thanked the caller for answers the caller had already volunteered, without promising that anyone will act on them.",
    "The agent spoke in the same language as the caller.",
]
SCENARIOS = {
    "en": "You are a date farm worker near Liwa calling Saqi on the phone. Speak short, simple English. "
          "First ask how long to water today. When asked whether you ran yesterday's minutes, say: partly, "
          "line 1 for 150 minutes, line 2 for 180. When asked if anything is broken, say a dripper on line 2 "
          "is leaking. Then say thank you, goodbye.",
    "ur": "You are a Pakistani date farm worker near Liwa calling Saqi on the phone. Speak ONLY Urdu, in Urdu "
          "script, from your very first sentence. Ask how long to water today (آج کتنی دیر پانی دوں؟). When asked "
          "about yesterday, say yes, you ran it. When asked if anything is broken, say no. Then say goodbye in Urdu.",
    "outbound_yes": "You are a date farm worker near Liwa. Saqi has just phoned you; you did not call it. Speak short, "
                    "simple English. After the greeting, say only: Yes. Do not ask any question yourself. When asked "
                    "about yesterday, say yes. When asked if anything is broken, say no. Then say okay, bye.",
}


def find_or_create_test(name: str, scenario: str) -> str:
    body = {"type": "simulation", "name": f"saqi-phone {name}", "simulation_scenario": scenario,
            "simulation_max_turns": 14, "success_conditions": CONDITIONS,
            "conversation_initiation_source": "twilio", "dynamic_variables": {"farm_id": "F-00"},
            "tool_mock_config": {"mocking_strategy": "selected", "mocked_tool_ids": []}}
    listing = el.request("GET", "/v1/convai/agent-testing", params={"search": body["name"], "page_size": 50})
    for t in listing.get("tests", []):
        if t.get("name") == body["name"]:
            el.request("PUT", f"/v1/convai/agent-testing/{t['id']}", body=body)
            return t["id"]
    return el.request("POST", "/v1/convai/agent-testing/create", body=body)["id"]


def check(name: str, run: dict) -> list[str]:
    turns = run.get("agent_responses") or []
    tool_text, said, heard, lines, called = "", "", "", [], False
    for t in turns:
        for tc in t.get("tool_calls") or []:
            called |= tc.get("tool_name") == "get_morning_line"
            lines.append(f"> tool call `{tc.get('tool_name')}` {tc.get('params_as_json', '')}")
        for tr in t.get("tool_results") or []:
            tool_text += " " + str(tr.get("result_value", ""))
            lines.append(f"> tool result {str(tr.get('result_value', ''))[:300]}...")
        msg = t.get("message") or ""
        if t.get("role") == "agent":
            said += " " + msg
        else:
            heard += " " + msg
        if msg:
            lines.append(f"**{t.get('role')}:** {msg}")
    stray = sorted(n for n in set(re.findall(r"\d{2,}", said)) if n not in tool_text and n not in heard)
    run_minutes = re.findall(r'"run_minutes":\s*(\d+)', tool_text)
    cond = run.get("condition_result") or {}
    checks = {
        "JUDGE": run.get("status") == "passed",
        "TOOL": called,
        "NUMBERS": bool(said) and not stray,
        "MINUTES": bool(run_minutes) and all(m in said for m in run_minutes),
    }
    OUT.mkdir(exist_ok=True)
    (OUT / f"{name}.md").write_text(
        f"# Simulated phone call: {name}\n\nRun on {time.strftime('%Y-%m-%d %H:%M')} (Mac local time), "
        f"farm F-00 (stand-in), tools live against Saqi's deployed service.\n\n"
        f"Checks: {checks}\n\nNumbers said that are not in a tool result: {stray or 'none'}\n\n"
        f"Evaluator: {cond.get('result')} {cond.get('rationale') or ''}\n\n" + "\n\n".join(lines) + "\n",
        encoding="utf-8")
    print(f"{name}: " + " ".join(f"{k}={'ok' if v else 'FAIL'}" for k, v in checks.items()))
    return [k for k, v in checks.items() if not v]


def main() -> int:
    names = sys.argv[1:] or list(SCENARIOS)
    agent_id = json.loads((HERE / "agent-id.json").read_text())["agent_id"]
    test_ids = {n: find_or_create_test(n, SCENARIOS[n]) for n in names}
    inv = el.request("POST", f"/v1/convai/agents/{agent_id}/run-tests",
                     body={"name": "saqi phone line", "tests": [{"test_id": t} for t in test_ids.values()]})
    inv_id = inv.get("id") or inv.get("test_invocation_id")
    for _ in range(60):
        got = el.request("GET", f"/v1/convai/test-invocations/{inv_id}")
        runs = got.get("test_runs") or []
        if runs and all(r.get("status") != "pending" for r in runs):
            break
        time.sleep(10)
    else:
        print("SIM FAIL: tests still pending after 10 minutes")
        return 1
    by_test = {r["test_id"]: r for r in runs}
    failed = {n: f for n, tid in test_ids.items() if (f := check(n, by_test.get(tid, {})))}
    print(f"SIM OK {len(names)}/{len(names)}" if not failed else f"SIM FAIL {failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
