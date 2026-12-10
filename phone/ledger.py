"""The call log: what each Saqi call collected (idea 2, the litres-not-pumped ledger).

  python3 ledger.py              # last 30 calls as a table
  python3 ledger.py --csv out.csv

For every conversation of the phone agent: date, length, status, and the four fields ElevenLabs
extracts after the call (ran_yesterday, minutes_said, problem_reported, language).
No phone number or transcript is written out.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import sys
from pathlib import Path

import el

ID_FILE = Path(__file__).resolve().parent / "agent-id.json"
FIELDS = ("ran_yesterday", "minutes_said", "problem_reported", "language")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--csv")
    args = ap.parse_args(argv)
    agent_id = json.loads(ID_FILE.read_text(encoding="utf-8"))["agent_id"]
    page = el.request("GET", "/v1/convai/conversations",
                      params={"agent_id": agent_id, "page_size": min(args.limit, 100)})
    rows = []
    for c in page.get("conversations", []):
        full = el.request("GET", f"/v1/convai/conversations/{c['conversation_id']}")
        got = (full.get("analysis") or {}).get("data_collection_results") or {}
        start = c.get("start_time_unix_secs")
        rows.append({
            "when_uae": dt.datetime.fromtimestamp(start, dt.timezone(dt.timedelta(hours=4))).strftime("%Y-%m-%d %H:%M") if start else "",
            "seconds": c.get("call_duration_secs", ""),
            "status": c.get("status", ""),
            "conversation": c["conversation_id"],
            **{f: str((got.get(f) or {}).get("value") or "") for f in FIELDS},
        })
    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ["when_uae"])
            w.writeheader()
            w.writerows(rows)
        print(f"LEDGER OK {len(rows)} calls -> {args.csv}")
        return 0
    for r in rows:
        print(" | ".join(str(v) for v in r.values()))
    print(f"LEDGER OK {len(rows)} calls")
    return 0


if __name__ == "__main__":
    sys.exit(main())
