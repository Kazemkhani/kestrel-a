"""The stand-in bundle: the bundle's real shape, made from invented inputs in fixtures/inputs/.

Run:  uv run python -m engine.standin --out fixtures/bundle [--install]

Every file says "fixture": true. Two runs give byte-identical files (sorted keys,
fixed ordering, no clock, no random numbers). --install copies the bundle into data/,
but only if data/meta.json is absent or itself says "fixture": true.

No coefficient appears here. The calculator's constants come only from
engine/constants.json once each is read at its source (WP-08), so the stand-in
morning file is a keep_usual day with those inputs null and the reason given.
WP-06 and WP-08 replace the insides of this file with calls to the real functions.
"""

from __future__ import annotations

import argparse
import io
import json
import math
import shutil
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
INPUTS = ROOT / "fixtures" / "inputs"
STANDIN = "STAND-IN: invented, not measured"
NOT_YET = "not yet read at its FAO source; the calculator's constants are checked in WP-08"


def num(value, unit, kind, source, assumption=None, why_missing=None) -> dict:
    n = {"value": value, "unit": unit, "kind": kind, "source": source}
    if assumption is not None:
        n["assumption"] = assumption
    if why_missing is not None:
        n["why_missing"] = why_missing
    return n


def _load(name: str) -> dict:
    return json.loads((INPUTS / name).read_text(encoding="utf-8"))


def _dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, sort_keys=True, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def _square(centre: list[float], offset_m: list[float], side_m: float) -> dict:
    lon0, lat0 = centre
    # Metres to degrees on a sphere: good enough to draw an invented square.
    m_per_deg_lat = math.pi * 6371000 / 180
    m_per_deg_lon = m_per_deg_lat * math.cos(math.radians(lat0))
    x0, y0 = offset_m
    corners = [(x0, y0), (x0 + side_m, y0), (x0 + side_m, y0 + side_m), (x0, y0 + side_m), (x0, y0)]
    ring = [[round(lon0 + x / m_per_deg_lon, 6), round(lat0 + y / m_per_deg_lat, 6)] for x, y in corners]
    return {"type": "Polygon", "coordinates": [ring]}


def _expand(recipe: dict, years: list[int]) -> list[float]:
    breaks = recipe["breaks"]
    out = []
    for y in years:
        if not breaks or y <= breaks[0][0]:
            base = breaks[0][1] if breaks else recipe["level"]
        elif y >= breaks[-1][0]:
            base = breaks[-1][1]
        else:
            for (ya, va), (yb, vb) in zip(breaks, breaks[1:]):
                if ya <= y <= yb:
                    base = va + (vb - va) * (y - ya) / (yb - ya)
                    break
        out.append(round(base + recipe["wiggle"] * math.sin(0.9 * y), 3))
    return out


def build_bundle(out_dir) -> list[Path]:
    out = Path(out_dir)
    place_in, vigour_in, farm_in = _load("place.json"), _load("vigour.json"), _load("farm-F-00.json")
    written: list[Path] = []

    def put(rel: str, obj) -> None:
        _dump(out / rel, obj)
        written.append(out / rel)

    first, last = vigour_in["first_year"], vigour_in["last_year"]
    years = list(range(first, last + 1))

    put("meta.json", {
        "fixture": True,
        "contract_version": "1",
        "product": "saqi",
        "built_at": farm_in["built_at"],
        "commit": "not applicable: stand-in made from fixtures/inputs",
        "period": {"from": str(first), "to": str(last)},
        "sources": [{
            "id": "stand-in",
            "publisher": "Team Visionary",
            "product": "invented inputs in fixtures/inputs",
            "fetched": "not fetched: invented",
            "terms": "invented for the stand-in; no outside data",
            "credit_line": "STAND-IN DATA, NOT A RESULT",
        }],
    })

    side = place_in["plot_side_m"]
    plots = []
    for p in place_in["plots"]:
        plots.append({
            "plot_id": p["plot_id"],
            "geometry": _square(place_in["cluster"]["centre"], p["offset_m"], side),
            "area_m2": num(side * side, "square metres", "simulated", STANDIN,
                           assumption="STAND-IN: an invented square with a side chosen by hand"),
            "farm_code": p["farm_code"],
            "location_public": p["location_public"],
        })
    rings = [pt for pl in plots for pt in pl["geometry"]["coordinates"][0]]
    bbox = [min(r[0] for r in rings), min(r[1] for r in rings), max(r[0] for r in rings), max(r[1] for r in rings)]
    put("place.json", {
        "fixture": True,
        "cluster": {"name_en": place_in["cluster"]["name_en"], "name_ar": place_in["cluster"]["name_ar"], "bbox": bbox},
        "plots": plots,
        "credit_line": place_in["credit_line"],
    })

    vplots = []
    for vp in vigour_in["plots"]:
        values = _expand(vp["recipe"], years)
        why = dict(vp.get("missing_years", {}))
        keep = vp.get("keep_only_years")
        for i, y in enumerate(years):
            if (keep is not None and y not in keep) or str(y) in why:
                values[i] = None
                why.setdefault(str(y), vp.get("missing_text", STANDIN))
        series = {"years": years, "values": values, "kind": "measured", "unit": "NDVI, no unit",
                  "source": "STAND-IN: invented series from a recipe in fixtures/inputs/vigour.json, not Landsat"}
        if why:
            series["why_missing"] = dict(sorted(why.items()))
        vplots.append({
            "plot_id": vp["plot_id"],
            "series": series,
            "label": {"state": vp["label"]["state"], "since_year": vp["label"]["since_year"],
                      "rule_version": "stand-in: invented label, no rule exists yet"},
            "stand_in_note": vp["why"],
        })
    put("vigour.json", {"fixture": True, "index": "NDVI", "method_ref": "docs/METHOD.md#vigour", "plots": vplots})

    frame_year = last
    img = Image.new("L", (8, 8))
    img.putdata([(x * 30 + y * 3) % 256 for y in range(8) for x in range(8)])
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    (out / "frames").mkdir(parents=True, exist_ok=True)
    (out / "frames" / f"{frame_year}.png").write_bytes(buf.getvalue())
    written.append(out / "frames" / f"{frame_year}.png")
    put("frames/frames.json", {
        "fixture": True,
        "bbox": bbox,
        "pixel_size_m": 30,
        "encoding": {"offset": -0.1, "scale": 0.004,
                     "note": "NDVI = offset + scale * pixel value; STAND-IN encoding for an invented image"},
        "crs": "EPSG:3857",
        "corners": [[bbox[0], bbox[3]], [bbox[2], bbox[3]], [bbox[2], bbox[1]], [bbox[0], bbox[1]]],
        "years": [frame_year],
        "credit_line": "STAND-IN: an invented 8 by 8 image, no imagery used",
    })

    measured = f"{STANDIN} (as if by a bucket test on {farm_in['bucket_test_date']})"
    lines = [{
        "line_id": ln["line_id"],
        "palms": num(ln["palms"], "palms", "measured", STANDIN),
        "emitters_per_palm": num(ln["emitters_per_palm"], "emitters per palm", "measured", STANDIN),
        "emitter_flow_l_per_h": num(ln["emitter_flow_l_per_h"], "litres per hour per emitter", "measured", measured),
        "current_run_minutes": num(ln["current_run_minutes"], "minutes", "measured", STANDIN),
    } for ln in farm_in["lines"]]
    wr = farm_in["well_reading"]
    put(f"farms/{farm_in['farm_code']}.json", {
        "fixture": True,
        "farm_code": farm_in["farm_code"],
        "consent_tier": farm_in["consent_tier"],
        "plots": [],
        "irrigation_method": farm_in["irrigation_method"],
        "palm_count": num(farm_in["palm_count"], "palms", "measured", STANDIN),
        "lines": lines,
        "well_readings": [{
            "date": wr["date"],
            "ec_ds_per_m": num(wr["ec_ds_per_m"], "dS/m", "measured", f"{STANDIN} (as if by a calibrated pen)"),
            "water_temp_c": num(wr["water_temp_c"], "degrees Celsius", "measured", STANDIN),
            "pen_calibrated": wr["pen_calibrated"],
            "above_pen_range": wr["above_pen_range"],
        }],
        "follow_days": [],
    })

    ln0 = farm_in["lines"][0]
    flow = ln0["emitters_per_palm"] * ln0["emitter_flow_l_per_h"]
    sx, sy = farm_in["palm_spacing_m"]
    null = lambda unit: num(None, unit, "simulated", "Saqi calculator, not run",  # noqa: E731
                            assumption="needs constants checked at source", why_missing=NOT_YET)
    put(f"morning/{farm_in['farm_code']}/{farm_in['morning_date']}.json", {
        "fixture": True,
        "status": "keep_usual",
        "inputs": {
            "et0_mm": num(farm_in["et0_mm_invented"], "millimetres per day", "simulated", STANDIN,
                          assumption="STAND-IN: an invented number in place of the Open-Meteo forecast"),
            "crop_factor": null("no unit"),
            "crop_need_mm": null("millimetres per day"),
            "area_per_palm_m2": num(sx * sy, "square metres per palm", "simulated", STANDIN,
                                    assumption="STAND-IN: invented palm spacing multiplied by invented row spacing"),
            "application_efficiency": null("fraction"),
            "water_ec_ds_per_m": num(wr["ec_ds_per_m"], "dS/m", "measured", f"{STANDIN} (as if by a calibrated pen)"),
            "soil_ec_threshold_ds_per_m": null("dS/m"),
            "leaching_fraction": null("fraction"),
            "flow_per_palm_l_per_h": num(flow, "litres per palm per hour", "simulated", STANDIN,
                                         assumption="STAND-IN: invented emitters per palm times invented emitter flow on line L1"),
        },
        "outputs": {
            "net_l_per_palm": null("litres per palm per day"),
            "gross_l_per_palm": null("litres per palm per day"),
            "run_minutes": null("minutes"),
            "current_run_minutes": num(ln0["current_run_minutes"], "minutes", "measured", STANDIN),
            "flush_day": None,
            "flush_minutes": null("minutes"),
            "week_total_l_per_palm": null("litres per palm per week"),
            "week_floor_l_per_palm": null("litres per palm per week"),
        },
        "safety": {"passed": False, "rule": "every constant checked at its source before any advice",
                   "reason": "constants not yet checked at source; keep your usual schedule"},
        "line_slots": {"date": farm_in["morning_date"], "day_name_en": farm_in["morning_day_name_en"]},
    })

    put("evidence.json", {
        "fixture": True,
        "backtest": {"status": "not run", "why": "STAND-IN: the backtest is WP-07"},
        "bucket_tests": [{
            "farm_code": farm_in["farm_code"], "date": farm_in["bucket_test_date"], "line_id": ln0["line_id"],
            "emitter_flow_l_per_h": num(ln0["emitter_flow_l_per_h"], "litres per hour per emitter", "measured", measured),
        }],
        "well_readings": [{
            "farm_code": farm_in["farm_code"], "date": wr["date"],
            "ec_ds_per_m": num(wr["ec_ds_per_m"], "dS/m", "measured", f"{STANDIN} (as if by a calibrated pen)"),
        }],
        "follow_runs": [],
        "confirmations": [],
        "cautions": ["STAND-IN DATA, NOT A RESULT: every number in this bundle is invented."],
        "tested_on": "Nobody: this is stand-in data.",
    })

    put("summary.json", {
        "fixture": True,
        "headlines": [{
            "id": "well_reading_f00",
            "label_en": "Well reading, farm F-00",
            "number": num(wr["ec_ds_per_m"], "dS/m", "measured", f"{STANDIN} (as if by a calibrated pen)"),
            "evidence_ref": "well_readings[0]",
        }],
    })
    return written


def install(bundle, data) -> bool:
    """Copy the bundle into data/, never over a real bundle. Returns True if copied."""
    bundle, data = Path(bundle), Path(data)
    meta = data / "meta.json"
    if meta.is_file():
        try:
            if json.loads(meta.read_text(encoding="utf-8")).get("fixture") is not True:
                return False
        except ValueError:
            return False
    for src in sorted(p for p in bundle.rglob("*") if p.is_file()):
        dst = data / src.relative_to(bundle)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
    return True


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", required=True, help="folder to write the bundle into")
    ap.add_argument("--install", action="store_true", help="also copy into data/ unless data/ holds a real bundle")
    args = ap.parse_args(argv)
    written = build_bundle(args.out)
    if args.install:
        if install(args.out, ROOT / "data"):
            print("INSTALLED into data/")
        else:
            print("NOT INSTALLED: data/ holds a real bundle (fixture false)")
    print(f"STANDIN OK: {len(written)} files in {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
