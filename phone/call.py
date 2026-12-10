"""Place one outbound Saqi call (the "morning call") to a person who agreed to be called.

  python3 call.py --to +9715XXXXXXXX --farm F-00 --yes

The number is used for this one call only: it is not written to any file or printed back.
Without --yes nothing is sent. Each call costs Twilio and ElevenLabs credit.
Last line: "CALL OK conversation=<id>" or "CALL FAIL: <reason>".
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import el

ID_FILE = Path(__file__).resolve().parent / "agent-id.json"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--to", required=True, help="E.164 number, like +9715XXXXXXXX")
    ap.add_argument("--farm", default="F-00")
    ap.add_argument("--yes", action="store_true", help="the person agreed to this call")
    args = ap.parse_args(argv)
    if not re.fullmatch(r"\+[1-9]\d{7,14}", args.to):
        print("CALL FAIL: --to must be an E.164 number such as +9715XXXXXXXX")
        return 1
    if not re.fullmatch(r"F-\d{2}", args.farm):
        print("CALL FAIL: --farm must look like F-00")
        return 1
    if not args.yes:
        print("CALL NOT SENT: add --yes once the person has agreed to be called")
        return 1
    if not ID_FILE.is_file():
        print("CALL FAIL: run sync.py first")
        return 1
    agent_id = json.loads(ID_FILE.read_text(encoding="utf-8"))["agent_id"]
    phone_id = el.cfg("ELEVENLABS_PHONE_NUMBER_ID")
    try:
        r = el.request("POST", "/v1/convai/twilio/outbound-call", body={
            "agent_id": agent_id,
            "agent_phone_number_id": phone_id,
            "to_number": args.to,
            "conversation_initiation_client_data": {"dynamic_variables": {"farm_id": args.farm}},
        })
    except el.ElevenLabsError as exc:
        print(f"CALL FAIL: {exc}")
        return 1
    if r.get("success") is False:
        print(f"CALL FAIL: {str(r.get('message'))[:200]}")
        return 1
    print(f"CALL OK conversation={r.get('conversation_id')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
