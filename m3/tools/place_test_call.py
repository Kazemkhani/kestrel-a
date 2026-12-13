"""One tester call through the working Saqi phone line, then a record without the phone number.

  python3 m3/tools/place_test_call.py --to +9715XXXXXXXX --tester T1-02 \\
      --consent "spoken, 14 Dec 16:00, Lane 5" --yes

Rules this script keeps:
  - Calls only with --yes and a --consent note. A call reaches a real person and costs Twilio
    and ElevenLabs credit: run it only with Amir's yes and the tester's agreement.
  - Uses the existing agent (phone/agent-id.json) and number (ELEVENLABS_PHONE_NUMBER_ID).
    Creates nothing in ElevenLabs or Twilio.
  - Passes session=tester as a dynamic variable (see m3/AGENT.md, S7; harmless if the prompt ignores it).
  - Waits for the call to end, then writes var/m3-calls/<tester>.json (gitignored): conversation id,
    seconds, status, whether get_morning_line was called, the data collection fields.
    Never the phone number, never the transcript. Download audio, with consent, from the
    ElevenLabs conversation page.
Last line: "TEST CALL OK <tester> conversation=<id>" or "TEST CALL FAIL ...".
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "phone"))
import el  # noqa: E402

ID_FILE = ROOT / "phone" / "agent-id.json"
OUT = ROOT / "var" / "m3-calls"
UAE = dt.timezone(dt.timedelta(hours=4))


def wait_for_end(conv_id: str, minutes: int = 6) -> dict:
    deadline = time.time() + minutes * 60
    got: dict = {}
    while time.time() < deadline:
        time.sleep(10)
        try:
            got = el.request("GET", f"/v1/convai/conversations/{conv_id}")
        except el.ElevenLabsError:
            continue
        if got.get("status") in ("done", "failed"):
            return got
    return got


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--to", required=True, help="E.164 number, like +9715XXXXXXXX. Never written anywhere.")
    ap.add_argument("--tester", required=True, help="tester code, like T1-02")
    ap.add_argument("--consent", required=True, help="how and when they agreed, and who asked")
    ap.add_argument("--farm", default="F-00")
    ap.add_argument("--yes", action="store_true", help="Amir agreed and the tester agreed to this call")
    args = ap.parse_args(argv)

    if not re.fullmatch(r"\+[1-9]\d{7,14}", args.to):
        print("TEST CALL FAIL: --to must be E.164, like +9715XXXXXXXX")
        return 1
    if not re.fullmatch(r"T[12]-\d{2}", args.tester):
        print("TEST CALL FAIL: --tester must look like T1-02")
        return 1
    if not re.fullmatch(r"F-\d{2}", args.farm):
        print("TEST CALL FAIL: --farm must look like F-00")
        return 1
    if not args.yes:
        print("TEST CALL NOT SENT: add --yes once Amir and the tester have agreed")
        return 1
    if not ID_FILE.is_file():
        print("TEST CALL FAIL: phone/agent-id.json not found; run python3 phone/sync.py once")
        return 1

    agent_id = json.loads(ID_FILE.read_text(encoding="utf-8"))["agent_id"]
    try:
        r = el.request("POST", "/v1/convai/twilio/outbound-call", body={
            "agent_id": agent_id,
            "agent_phone_number_id": el.cfg("ELEVENLABS_PHONE_NUMBER_ID"),
            "to_number": args.to,
            "conversation_initiation_client_data": {
                "dynamic_variables": {"farm_id": args.farm, "session": "tester"}},
        })
    except el.ElevenLabsError as exc:
        print(f"TEST CALL FAIL: {exc}")
        return 1
    conv_id = r.get("conversation_id")
    if r.get("success") is False or not conv_id:
        print(f"TEST CALL FAIL: {str(r.get('message'))[:200]}")
        return 1
    print(f"calling {args.tester}, conversation {conv_id}; waiting for the call to end")

    full = wait_for_end(conv_id)
    meta = full.get("metadata") or {}
    tools_called = sorted({
        (tc.get("tool_name") or tc.get("name") or "")
        for turn in full.get("transcript") or []
        for tc in (turn.get("tool_calls") or [])
    } - {""})
    fields = (full.get("analysis") or {}).get("data_collection_results") or {}
    record = {
        "tester": args.tester,
        "placed_uae": dt.datetime.now(UAE).strftime("%Y-%m-%d %H:%M"),
        "route": "Saqi called them (outbound, Twilio through ElevenLabs)",
        "consent": args.consent,
        "farm": args.farm,
        "conversation_id": conv_id,
        "status": full.get("status"),
        "seconds": meta.get("call_duration_secs"),
        "tools_called": tools_called,
        "morning_line_called": "get_morning_line" in tools_called,
        "fields": {k: (v or {}).get("value") for k, v in fields.items()},
        "note": "No phone number or transcript is kept here. Audio, with consent, is on the ElevenLabs conversation page.",
    }
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{args.tester}.json"
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"record written to {path.relative_to(ROOT)}")
    print(f"TEST CALL OK {args.tester} conversation={conv_id}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
