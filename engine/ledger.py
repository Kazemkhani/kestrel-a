"""The water ledger: how much water each line of a farm was given, and when, kept for later reference.

    python -m engine.ledger add --farm F-01 --date 2026-12-14 --line L1 --minutes 120 --by young_recorder
    python -m engine.ledger add --farm F-01 --date 2026-12-14 --line L2 --minutes 125 --by worker --how reported
    python -m engine.ledger show --farm F-01 --by week                 # litres used against litres advised
    python -m engine.ledger show --farm F-01 --from 2026-12-01 --csv water.csv

One entry is one run of one line on one day. Each entry keeps, as they were on the day it was written:
the minutes run; the line's palms and its flow per palm from the farm profile's bucket test (the same
average engine/morning.py uses); the litres that makes (minutes x flow per palm x palms), or the litres a
meter read, when there is a meter; and the minutes Saqi advised for that day, when the calculator had an
answer. Keeping these on the entry means a later bucket test or a new constant never rewrites the past.

Who recorded it is kept as a role, never a name: owner, worker, team, or young_recorder. A young
recorder is a young person of the farm's family or a local student who times the run with a phone and
writes it down; it is the farm's first job for the next generation, and it makes the ledger more exact,
since a timed run beats a remembered one. No name, age, phone number or school is ever written.

Append-only: an entry is never edited or deleted. A mistake is fixed by a new entry with --corrects
<entry_id>; the old one then drops out of every total, and both stay in the file.

Where it is kept: real farms in private/ledger/<farm>.jsonl (private/ is never committed), the stand-in
F-00 in var/ledger/ (never committed either), or the folder named by SAQI_LEDGER_DIR.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import secrets
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

from engine.farms import load_farm
from engine.morning import bucket_flows
from engine.weather import UAE

ROOT = Path(__file__).resolve().parents[1]
FORMAT = "saqi-water-ledger-1"
ROLES = ("owner", "worker", "team", "young_recorder")
HOWS = ("timed", "reported", "meter")
PERIODS = ("day", "week", "month")
ENTRY_ID = re.compile(r"^[0-9a-f]{12}$")
MAX_MINUTES = 24 * 60
STANDIN_SOURCE = "STAND-IN: invented, not measured"

clock = lambda: datetime.now(UAE)  # noqa: E731 - replaced in tests


class LedgerError(ValueError):
    pass


# ---------------------------------------------------------------- where it lives


def ledger_dir(farm: dict) -> Path:
    env = os.environ.get("SAQI_LEDGER_DIR")
    if env:
        return Path(env)
    return ROOT / ("var" if farm.get("stand_in") else "private") / "ledger"


def ledger_path(farm: dict) -> Path:
    return ledger_dir(farm) / f"{farm['farm_id']}.jsonl"


def read(farm: dict) -> list[dict]:
    """Every entry in the order it was written, corrections included."""
    path = ledger_path(farm)
    if not path.is_file():
        return []
    out = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.strip():
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise LedgerError(f"{path.name} line {n} is not JSON: {exc}") from None
    return out


def standing(entries: list[dict]) -> list[dict]:
    """The entries that count: every entry that a later one does not correct."""
    corrected = {e["corrects"] for e in entries if e.get("corrects")}
    return [e for e in entries if e["entry_id"] not in corrected]


# ---------------------------------------------------------------- one entry


def line_of(farm: dict, line_id: str) -> dict:
    for line in farm.get("lines") or []:
        if line.get("line_id") == line_id:
            return line
    known = ", ".join(x.get("line_id", "?") for x in farm.get("lines") or []) or "none"
    raise LedgerError(f"{farm['farm_id']} has no line {line_id!r} (lines: {known})")


def flow_per_palm(line: dict) -> float | None:
    """Litres per palm per minute: the bucket test's mean emitter flow times emitters per palm, as morning.py."""
    flows = bucket_flows(line)
    emitters = line.get("emitters_per_palm")
    if not flows or not isinstance(emitters, (int, float)) or emitters <= 0:
        return None
    return sum(flows) / len(flows) * emitters


def saved_morning(farm_id: str, day: date) -> dict | None:
    """The morning line as it was written that day (python -m engine.morning --write), if it was."""
    for folder in (ROOT / "private" / "morning", ROOT / "data" / "morning"):
        path = folder / farm_id / f"{day.isoformat()}.json"
        if path.is_file():
            try:
                m = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                return None
            return m if isinstance(m.get("lines"), list) and isinstance(m.get("flush"), dict) else None
    return None


def advised_minutes(farm_id: str, day: date, line_id: str) -> tuple[int | None, str]:
    """What Saqi advised for this line on this day, flush included on the flush day; or None and why.
    The line saved that morning comes first; otherwise the calculator is asked, which can answer only
    while the weather forecast covers the day (today, in practice)."""
    from engine.morning import run_for

    m = saved_morning(farm_id, day)
    if m is None:
        try:
            m, _, _ = run_for(farm_id, day)
        except Exception as exc:  # the ledger is written even when the calculator cannot answer
            return None, f"the calculator could not run: {exc}"
    if m.get("status") != "advice":
        return None, f"Saqi gave no advice that day ({(m.get('refusal') or {}).get('code', 'keep_usual')})"
    for x in m["lines"]:
        if x["line_id"] == line_id:
            run = x["run_minutes"]["value"]
            flush = x["flush_minutes"]["value"] if m["flush"].get("day") == day.isoformat() else 0
            return run + flush, f"Saqi calculator, morning line for {day.isoformat()}"
    return None, f"the morning line has no {line_id}"


def make_entry(farm: dict, day: date, line_id: str, minutes: float, by: str, how: str = "timed",
               meter_litres: float | None = None, corrects: str | None = None,
               advised: tuple[int | None, str] | None = None) -> dict:
    if by not in ROLES:
        raise LedgerError(f"--by must be one of {', '.join(ROLES)}")
    if how not in HOWS:
        raise LedgerError(f"--how must be one of {', '.join(HOWS)}")
    if not isinstance(minutes, (int, float)) or not 0 <= minutes <= MAX_MINUTES:
        raise LedgerError(f"minutes must be between 0 and {MAX_MINUTES}, got {minutes!r}")
    if how == "meter" and meter_litres is None:
        raise LedgerError("--how meter needs --meter-litres")
    if meter_litres is not None and (not isinstance(meter_litres, (int, float)) or meter_litres < 0):
        raise LedgerError("--meter-litres must be a number of litres, 0 or more")
    today = clock().date()
    if day > today:
        raise LedgerError(f"{day.isoformat()} is in the future: the ledger records water already given")
    if corrects is not None:
        if not ENTRY_ID.match(corrects):
            raise LedgerError(f"--corrects takes an entry id like 3f9a0c1d2e4b, got {corrects!r}")
        if not any(e["entry_id"] == corrects for e in read(farm)):
            raise LedgerError(f"no entry {corrects} in {farm['farm_id']}'s ledger")
    line = line_of(farm, line_id)
    palms = line.get("palms")
    flow = flow_per_palm(line)
    stand_in = bool(farm.get("stand_in"))
    if meter_litres is not None:
        litres, litres_how = float(meter_litres), "read from a water meter"
    elif flow is not None and isinstance(palms, (int, float)):
        litres = minutes * flow * palms
        bt = (line.get("bucket_test") or {}).get("date", "an undated day")
        litres_how = f"minutes x flow per palm (bucket test on {bt}) x palms"
    else:
        litres, litres_how = None, "no bucket test or palm count in the farm profile, so no litres"
    adv, adv_how = advised if advised is not None else advised_minutes(farm["farm_id"], day, line_id)
    return {
        "format": FORMAT,
        "entry_id": secrets.token_hex(6),
        "farm_id": farm["farm_id"],
        "date": day.isoformat(),
        "line_id": line_id,
        "minutes_run": minutes,
        "how": how,
        "recorded_by_role": by,
        "palms": palms,
        "flow_per_palm_l_per_min": round(flow, 4) if flow is not None else None,
        "litres": round(litres, 1) if litres is not None else None,
        "litres_how": litres_how,
        "advised_minutes": adv,
        "advised_how": adv_how,
        "advised_litres": (round(adv * flow * palms, 1) if adv is not None and flow is not None
                           and isinstance(palms, (int, float)) else None),
        "recorded_at": clock().replace(microsecond=0).isoformat(),
        "corrects": corrects,
        "stand_in": stand_in,
        "source": STANDIN_SOURCE if stand_in else f"recorded by the farm's {by.replace('_', ' ')}, {how}",
    }


def add(farm: dict, entry: dict) -> dict:
    path = ledger_path(farm)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return entry


# ---------------------------------------------------------------- totals


def period_of(day: str, by: str) -> str:
    d = date.fromisoformat(day)
    if by == "week":  # the week starting Saturday, as a Liwa farm's week runs
        start = d - timedelta(days=(d.weekday() - 5) % 7)
        return start.isoformat()
    if by == "month":
        return day[:7]
    return day


def summarise(entries: list[dict], by: str = "day", frm: str | None = None, to: str | None = None) -> dict:
    """Totals per day, week (from Saturday) or month: litres given, litres advised where Saqi had an answer,
    and the difference on the days both are known. Counts only; who recorded is counted by role."""
    if by not in PERIODS:
        raise LedgerError(f"--by must be one of {', '.join(PERIODS)}")
    rows: dict[str, dict] = defaultdict(lambda: {"litres": 0.0, "runs": 0, "runs_without_litres": 0,
                                                 "litres_on_advised_runs": 0.0, "advised_litres": 0.0,
                                                 "runs_with_advice": 0, "days": set()})
    roles: Counter = Counter()
    kept = [e for e in standing(entries) if (frm is None or e["date"] >= frm) and (to is None or e["date"] <= to)]
    for e in kept:
        r = rows[period_of(e["date"], by)]
        r["runs"] += 1
        r["days"].add(e["date"])
        roles[e["recorded_by_role"]] += 1
        if e["litres"] is None:
            r["runs_without_litres"] += 1
            continue
        r["litres"] += e["litres"]
        if e.get("advised_litres") is not None:
            r["runs_with_advice"] += 1
            r["advised_litres"] += e["advised_litres"]
            r["litres_on_advised_runs"] += e["litres"]
    periods = []
    for key in sorted(rows):
        r = rows[key]
        advised = r["runs_with_advice"] > 0
        periods.append({
            "period": key,
            "days_recorded": len(r["days"]),
            "runs": r["runs"],
            "litres": round(r["litres"], 1),
            "runs_without_litres": r["runs_without_litres"],
            "runs_with_advice": r["runs_with_advice"],
            "advised_litres": round(r["advised_litres"], 1) if advised else None,
            "over_advice_litres": round(r["litres_on_advised_runs"] - r["advised_litres"], 1) if advised else None,
        })
    return {
        "by": by,
        "from": frm,
        "to": to,
        "periods": periods,
        "total_litres": round(sum(p["litres"] for p in periods), 1),
        "entries_by_role": {role: roles.get(role, 0) for role in ROLES},
        "stand_in": any(e.get("stand_in") for e in kept),
        "litres_note": "litres are minutes x the bucket-test flow per palm x palms, unless a meter was read; "
                       "over_advice_litres compares only the runs that had a Saqi answer that day",
    }


# ---------------------------------------------------------------- the command


def fmt(n) -> str:
    return "n/a" if n is None else f"{n:,.0f}"


def show(summary: dict, out=None) -> None:
    out = out or sys.stdout
    if summary["stand_in"]:
        print("STAND-IN DATA, NOT A RESULT", file=out)
    print(f"{'period':<12}{'days':>5}{'runs':>6}{'litres':>12}{'advised':>12}{'over advice':>13}", file=out)
    for p in summary["periods"]:
        print(f"{p['period']:<12}{p['days_recorded']:>5}{p['runs']:>6}{fmt(p['litres']):>12}"
              f"{fmt(p['advised_litres']):>12}{fmt(p['over_advice_litres']):>13}", file=out)
    roles = ", ".join(f"{k.replace('_', ' ')} {v}" for k, v in summary["entries_by_role"].items())
    print(f"total litres {fmt(summary['total_litres'])}; entries by {roles}", file=out)


def write_csv(entries: list[dict], path: Path) -> int:
    cols = ("date", "line_id", "minutes_run", "how", "recorded_by_role", "palms", "flow_per_palm_l_per_min",
            "litres", "litres_how", "advised_minutes", "advised_litres", "advised_how", "entry_id", "corrects",
            "recorded_at", "source")
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for e in sorted(entries, key=lambda e: (e["date"], e["line_id"], e["recorded_at"])):
            w.writerow(e)
    return len(entries)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m engine.ledger", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add", help="record one run of one line")
    a.add_argument("--farm", required=True)
    a.add_argument("--date", required=True, help="the day the water was given, like 2026-12-14")
    a.add_argument("--line", required=True, help="the line id in the farm profile, like L1")
    a.add_argument("--minutes", required=True, type=float)
    a.add_argument("--by", required=True, choices=ROLES, help="who recorded it, as a role")
    a.add_argument("--how", default="timed", choices=HOWS)
    a.add_argument("--meter-litres", type=float)
    a.add_argument("--corrects", help="the entry id this one replaces")
    s = sub.add_parser("show", help="totals per day, week or month")
    s.add_argument("--farm", required=True)
    s.add_argument("--by", default="day", choices=PERIODS)
    s.add_argument("--from", dest="frm")
    s.add_argument("--to")
    s.add_argument("--json", action="store_true", help="print the totals as JSON")
    s.add_argument("--csv", type=Path, help="also write every standing entry to this file")
    args = ap.parse_args(argv)
    try:
        farm = load_farm(args.farm)
        if args.cmd == "add":
            try:
                day = date.fromisoformat(args.date)
            except ValueError:
                raise LedgerError(f"--date looks like 2026-12-14, got {args.date!r}") from None
            e = add(farm, make_entry(farm, day, args.line, args.minutes, args.by, args.how, args.meter_litres,
                                     args.corrects))
            print(f"LEDGER {e['farm_id']} {e['date']} {e['line_id']} {fmt(e['minutes_run'])} min, "
                  f"{fmt(e['litres'])} L (advised {fmt(e['advised_litres'])} L) entry {e['entry_id']}")
            return 0
        for d in (args.frm, args.to):
            if d is not None:
                date.fromisoformat(d)
        entries = read(farm)
        summary = summarise(entries, args.by, args.frm, args.to)
        if args.json:
            print(json.dumps(summary, indent=2))
        else:
            show(summary)
        if args.csv:
            kept = [e for e in standing(entries) if (args.frm is None or e["date"] >= args.frm)
                    and (args.to is None or e["date"] <= args.to)]
            print(f"wrote {write_csv(kept, args.csv)} entries to {args.csv}")
        return 0
    except (LedgerError, ValueError, LookupError) as exc:
        print(f"ledger: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
