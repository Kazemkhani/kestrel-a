"""The home page's forty-year grid: web/story/cells.json, made from the real Mezaira'a cluster bundle.

Reads cluster/place.json (each cell's row and column), cluster/vigour.json (each cell's measured palm vigour by
year, the bare-sand level and the sand step) and cluster/summary.json (cells lost by year). Writes one small file
the home page reads instead of the 500 KB vigour.json:

  years   1986 to 2025
  cols, rows
  bare    the cluster's lost cells by each year (cumulative, from summary.json)
  cells   [{id, c, r, s (2025 state), v}] where v holds one digit a year, 0 to 9: how far the cell's vigour sat
          above bare sand that year (0 = within one sand step of bare sand, 9 = 0.12 NDVI or more above it).
          A year with too few clear views repeats the year before (the first known year fills any years before it).

The digits are for drawing only; every number the page states comes from summary.json and is said so.
Run: uv run python scripts/story_data.py [--check]   (--check exits 1 if the file on disk differs)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "story" / "cells.json"
FIRST, LAST = 1986, 2025
SPAN = 0.12  # NDVI above (bare sand + one sand step) drawn as fully green


def build() -> dict:
    place = json.loads((ROOT / "cluster" / "place.json").read_text(encoding="utf-8"))
    vig = json.loads((ROOT / "cluster" / "vigour.json").read_text(encoding="utf-8"))
    summary = json.loads((ROOT / "cluster" / "summary.json").read_text(encoding="utf-8"))
    years = list(range(FIRST, LAST + 1))
    bare = dict(zip(vig["bare_sand_level"]["years"], vig["bare_sand_level"]["values"]))
    step = vig["sand_step"]["value"]
    by_id = {p["plot_id"]: p for p in vig["plots"]}
    cells = []
    for c in place["plots"]:
        p = by_id[c["plot_id"]]
        series = dict(zip(p["series"]["years"], p["series"]["values"]))
        known = [series[y] for y in years if series.get(y) is not None]
        last = known[0] if known else None
        digits = []
        for y in years:
            v = series.get(y)
            if v is None:
                v = last
            last = v
            b = bare.get(y)
            if v is None or b is None:
                digits.append("0")
                continue
            t = max(0.0, min(1.0, (v - b - step) / SPAN))
            digits.append(str(round(t * 9)))
        cells.append({"id": c["plot_id"], "c": c["col"], "r": c["row"], "s": p["label"]["state"],
                      "v": "".join(digits)})
    lb = summary["lost_by_year"]
    running, lost = 0, []
    per_year = dict(zip(lb["years"], lb["values"]))
    for y in range(min(lb["years"]), LAST + 1):
        running += per_year.get(y, 0)
        if y >= FIRST:
            lost.append(running)
    heads = {h["id"]: h["value"] for h in summary["headlines"]}
    return {"source": "made by scripts/story_data.py from cluster/place.json, cluster/vigour.json and "
                      "cluster/summary.json; for drawing only",
            "years": years, "cols": place["grid"]["cols"], "rows": place["grid"]["rows"],
            "cells_total": heads["cells"], "lost_2025": heads["lost_2025"], "lost_by_year": lost,
            "cells": cells}


def text() -> str:
    return json.dumps(build(), ensure_ascii=False, separators=(",", ":")) + "\n"


def main(argv: list[str]) -> int:
    t = text()
    if "--check" in argv:
        ok = OUT.is_file() and OUT.read_text(encoding="utf-8") == t
        print("STORY DATA OK" if ok else "STORY DATA STALE: run scripts/story_data.py")
        return 0 if ok else 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(t, encoding="utf-8")
    print(f"STORY DATA {OUT.relative_to(ROOT)} {len(t)} bytes")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
