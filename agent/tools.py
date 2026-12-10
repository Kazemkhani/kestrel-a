"""What Saqi's two tools hand the agent: short, spoken-ready views of our own data.

- `morning_line_view` turns the calculator's answer (GET /api/morning-line, or the contract stub
  until it lands) into the few numbers the agent may say. It never fills a gap: if a number it
  needs is missing, the view says so and the agent must say it cannot answer.
- `farm_history` reads the map bundles: the farm's own plots from the stand-in bundle (data/) and
  the forty-year summary of the real Mezaira'a cluster (cluster/).

Both return plain dicts that become JSON. Nothing here calls the network.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NO_ANSWER = ("Data not available: say that you cannot give these numbers right now and that the "
             "farm card has them, or the person who sends the morning line. Do not guess a number.")
NOT_AVAILABLE = "this farm's data is not available here"


def is_stand_in_farm(farm: str, root: Path = ROOT) -> bool:
    """A stand-in farm is open to everyone; any other farm needs its private link's token."""
    for base in (root / "data" / "farms", root / "dist" / "site" / "data" / "farms"):
        path = base / f"{farm}.json"
        if path.is_file():
            return json.loads(path.read_text(encoding="utf-8")).get("fixture") is True
    return False


def stand_in_farms(root: Path = ROOT) -> list[str]:
    """The farm codes anyone may ask about: the stand-in farms in data/farms/."""
    for base in (root / "data" / "farms", root / "dist" / "site" / "data" / "farms"):
        if base.is_dir():
            return sorted(p.stem for p in base.glob("*.json") if is_stand_in_farm(p.stem, root))
    return []


def not_available(tool: str, farm: str) -> dict:
    """The one answer for an unknown farm, a real farm without its token, or a refused token.
    It says the same thing in every case, so it does not reveal which farms exist."""
    return {"tool": tool, "ok": False, "farm": farm, "error": NOT_AVAILABLE, "what_to_do": NO_ANSWER}
STAND_IN_NOTE = ("This farm is a STAND-IN: its numbers are invented for the demonstration, not a "
                 "result. Say so once, in plain words, the first time you give its numbers.")
VIGOUR_LINE = "Palm vigour from Landsat (satellite), not a salt measurement"
LABEL_MEANINGS = {
    "steady": "palm vigour inside this plot's own usual range",
    "slipping": "palm vigour falling, at or below half of its own best years",
    "lost": "had palm cover, and the last three years show bare ground",
    "failing": "palm vigour far below this plot's own best years",
    "bare": "no palm signal left",
    "not_enough_data": "too few clear satellite images to say",
}


def num(x):
    """The value of a number object ({"value": ...}) or of a bare number; None when absent."""
    if isinstance(x, dict):
        x = x.get("value")
    if isinstance(x, bool):
        return None
    if isinstance(x, (int, float)):
        return int(x) if float(x).is_integer() else x
    return None


def _failed(farm: str | None, why: str) -> dict:
    return {"tool": "get_morning_line", "ok": False, "farm": farm, "error": why, "what_to_do": NO_ANSWER}


def _working_lines(working) -> list[str]:
    out = []
    for w in (working or [])[:8]:
        if not isinstance(w, dict):
            continue
        value = w.get("value")
        shown = "not given" if value is None else f"{value} {w.get('unit', '')}".strip()
        out.append(f"{w.get('what', 'step')}: {shown} ({w.get('kind', 'unknown kind')}; "
                   f"source: {w.get('source', 'not stated')})")
    return out


def morning_line_view(payload: dict | None) -> dict:
    """The agent's view of one morning line. Exactly the calculator's numbers, or a refusal."""
    if not isinstance(payload, dict):
        return _failed(None, "the calculator gave no answer")
    farm = payload.get("farm")
    status = payload.get("status")
    view = {
        "tool": "get_morning_line",
        "ok": True,
        "farm": farm,
        "stand_in": payload.get("fixture") is True,
        "contract_stub": payload.get("stub") is True,
        "date": payload.get("date"),
        "day": payload.get("day_name"),
        "status": status,
    }
    if status == "keep_usual":
        reason = (payload.get("safety") or {}).get("reason")
        view.update(lines=[], flush=None,
                    advice="Keep your usual schedule. Saqi has no new advice today.",
                    reason=reason or "not stated")
    elif status == "advice":
        lines = []
        for line in payload.get("lines") or []:
            run = num((line or {}).get("run_minutes"))
            if run is None:
                return _failed(farm, f"line {(line or {}).get('line_id')} has no run minutes")
            lines.append({"line": line.get("line_id"), "run_minutes": run,
                          "usual_minutes": num(line.get("current_run_minutes"))})
        if not lines:
            return _failed(farm, "the answer has advice but no lines")
        flush = payload.get("flush")
        if isinstance(flush, dict) and num(flush.get("minutes_per_line")) is not None:
            flush = {"day": flush.get("day_name"), "date": flush.get("date"),
                     "minutes_per_line": num(flush.get("minutes_per_line"))}
        else:
            flush = None
        view.update(lines=lines, flush=flush)
    else:
        return _failed(farm, f"unknown status {status!r}")
    view["say_this"] = payload.get("spoken_text")
    view["say_this_language"] = payload.get("spoken_lang") or payload.get("lang")
    view["working"] = _working_lines(payload.get("working"))
    notes = ["Every number you say must be one of the numbers above, exactly."]
    if view["stand_in"]:
        notes.append(STAND_IN_NOTE)
    if view["contract_stub"]:
        notes.append("These numbers come from a contract stub while the calculator is finished.")
    view["notes_for_saqi"] = notes
    return view


def _bundle(name: str, root: Path) -> Path:
    """The folder of a bundle (data or cluster), in the repository or in the built site."""
    for base in (root / name, root / "dist" / "site" / name):
        if (base / "meta.json").is_file():
            return base
    raise FileNotFoundError(f"bundle {name}/ not found")


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _cluster_summary(root: Path) -> dict:
    base = _bundle("cluster", root)
    summary, meta = _read(base / "summary.json"), _read(base / "meta.json")
    heads = {h["id"]: h for h in summary.get("headlines", [])}
    lost = summary.get("lost_by_year") or {}
    pairs = [(y, v) for y, v in zip(lost.get("years", []), lost.get("values", [])) if v]
    peak = max(pairs, key=lambda p: (p[1], -p[0])) if pairs else None
    first_head = next(iter(heads.values()), {})
    return {
        "name": (_read(base / "place.json").get("cluster") or {}).get("name_en", "Mezaira'a cluster"),
        "stand_in": meta.get("fixture") is True,
        "what_is_counted": "cells of 90 metres on the map, not farms",
        "years": first_head.get("source", "").rsplit("scenes, ", 1)[-1] or None,
        "cells": num(heads.get("cells")),
        "steady_2025": num(heads.get("steady_2025")),
        "slipping_2025": num(heads.get("slipping_2025")),
        "lost_by_2025": num(heads.get("lost_2025")),
        "no_label_2025": num(heads.get("no_label_2025")),
        "first_cell_lost_in": pairs[0][0] if pairs else None,
        "most_cells_lost_in_one_year": {"year": peak[0], "cells": peak[1]} if peak else None,
        "how": first_head.get("assumption"),
        "source": first_head.get("source"),
    }


def farm_history(farm: str, root: Path = ROOT) -> dict | None:
    """The farm's plots and the forty-year cluster summary, or None for an unknown farm."""
    base = _bundle("data", root)
    place, vigour, meta = _read(base / "place.json"), _read(base / "vigour.json"), _read(base / "meta.json")
    plots = [p for p in place.get("plots", []) if p.get("farm_code") == farm]
    if not plots:
        return None
    labels = {p["plot_id"]: p.get("label") or {} for p in vigour.get("plots", [])}
    farm_plots = []
    for p in plots:
        label = labels.get(p["plot_id"], {})
        state = label.get("state")
        farm_plots.append({"plot": p["plot_id"], "label": state, "since_year": label.get("since_year"),
                           "meaning": LABEL_MEANINGS.get(state, "no label"),
                           "label_rule": label.get("rule_version")})
    view = {
        "tool": "get_farm_history",
        "ok": True,
        "farm": farm,
        "stand_in": meta.get("fixture") is True,
        "farm_plots": farm_plots,
        "screen_line": VIGOUR_LINE,
        "neighbourhood": _cluster_summary(root),
        "notes_for_saqi": [
            "Say steady, slipping or lost about palms on a plot or a cell, never about a person or a farm's care.",
            "Satellite vigour is not a salt measurement and does not say why palms declined. The owner knows why.",
            "Every number you say must be one of the numbers above, exactly.",
        ],
    }
    if view["stand_in"]:
        view["notes_for_saqi"].insert(0, STAND_IN_NOTE.replace("its numbers are", "its plots and labels are"))
    return view
