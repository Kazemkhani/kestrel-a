"""Check-in 2 first work: forty years of palm vigour for one plot that went bare and one neighbour.

Run: uv run python -m engine.checkin2_pair [--refresh]

Reads the two polygons in engine/plots_checkin2.geojson, reads every Tier 1 Landsat Collection 2
Level-2 scene over them from 1984 to 2025 (method: docs/METHOD.md#vigour), and writes into
docs/checkin2/: scenes.json (every scene and its value per plot), pair.json (the two annual series
in the contract's shape), vigour-pair.svg (the chart) and four true-colour images.

Scene values are cached in var/checkin2-scenes.json; --refresh reads them again.
Last line: "PAIR OK: P-901 <n> years, P-902 <n> years" (years with a value).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw

from engine.vigour import annual_series, load_constants, read_rgb, read_scene_values, search_items

ROOT = Path(__file__).resolve().parents[1]
PLOTS = ROOT / "engine" / "plots_checkin2.geojson"
OUT = ROOT / "docs" / "checkin2"
CACHE = ROOT / "var" / "checkin2-scenes.json"
SENSOR = {"landsat-4": "Landsat 4", "landsat-5": "Landsat 5", "landsat-7": "Landsat 7",
          "landsat-8": "Landsat 8", "landsat-9": "Landsat 9"}
VIGOUR_LINE = "Palm vigour from Landsat (satellite), not a salt measurement"
CATALOGUE = "https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2"


def credit(platform: str) -> str:
    return f"{SENSOR[platform]} image courtesy of the U.S. Geological Survey"


def bbox_of(geoms: list[dict], pad: float) -> list[float]:
    xs = [x for g in geoms for x, _ in g["coordinates"][0]]
    ys = [y for g in geoms for _, y in g["coordinates"][0]]
    return [min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad]


def read_all(geoms: list[dict], c: dict, refresh: bool) -> list[dict]:
    if CACHE.is_file() and not refresh:
        return json.loads(CACHE.read_text())
    bbox = bbox_of(geoms, 0.002)
    comp = c["composite"]
    items = []
    for year in range(comp["first_year"], comp["last_year"] + 1):
        items.extend(search_items(bbox, year, comp["months"]))

    def one(item):
        try:
            vals = read_scene_values(item, geoms, c)
            err = None
        except Exception as exc:  # a scene that cannot be read is recorded, never guessed
            vals, err = [None] * len(geoms), f"{type(exc).__name__}: {exc}"[:200]
        return {"scene_id": item["id"], "date": item["properties"]["datetime"][:10],
                "platform": item["properties"]["platform"],
                "cloud_cover_percent": item["properties"].get("eo:cloud_cover"),
                "values": [None if v is None else round(v, 4) for v in vals], "read_error": err}

    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = list(pool.map(one, items))
    rows.sort(key=lambda r: (r["date"], r["scene_id"]))
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(rows, indent=1))
    return rows


def svg_chart(series: list[tuple[str, str, dict, str, str]], credit_line: str) -> str:
    w, h, left, right, top, bottom = 760, 440, 64, 24, 84, 96
    years = series[0][2]["years"]
    vals = [v for _, _, s, _, _ in series for v in s["values"] if v is not None]
    y0, y1 = 0.0, math.ceil((max(vals) + 0.02) * 10) / 10
    x0, x1 = years[0], years[-1]

    def px(y):
        return left + (y - x0) / (x1 - x0) * (w - left - right)

    def py(v):
        return top + (1 - (v - y0) / (y1 - y0)) * (h - top - bottom)

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" '
           'font-family="Helvetica, Arial, sans-serif" role="img" '
           'aria-label="Palm vigour of two plots near Mezaira\'a, every year from 1984 to 2025">',
           f'<rect width="{w}" height="{h}" fill="#ffffff"/>',
           f'<text x="{left}" y="26" font-size="17" font-weight="700" fill="#1a1a1a">'
           "Palm vigour (NDVI), two plots near Mezaira&#8217;a, Liwa</text>",
           f'<text x="{left}" y="46" font-size="13" fill="#333">{VIGOUR_LINE}.</text>',
           f'<text x="{left}" y="64" font-size="13" fill="#333">Each point: the median of that year&#8217;s clear Landsat views. '
           "A gap: too few clear views that year.</text>"]
    tick = 0.0
    while tick <= y1 + 1e-9:
        y = py(tick)
        out.append(f'<line x1="{left}" y1="{y:.1f}" x2="{w - right}" y2="{y:.1f}" stroke="#e3e3e3"/>')
        out.append(f'<text x="{left - 8}" y="{y + 4:.1f}" font-size="12" text-anchor="end" fill="#444">{tick:.1f}</text>')
        tick += 0.1
    for yr in range(x0 - x0 % 5 + 5 if x0 % 5 else x0, x1 + 1, 5):
        x = px(yr)
        out.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{h - bottom}" stroke="#f0f0f0"/>')
        out.append(f'<text x="{x:.1f}" y="{h - bottom + 18}" font-size="12" text-anchor="middle" fill="#444">{yr}</text>')
    out.append(f'<line x1="{left}" y1="{h - bottom}" x2="{w - right}" y2="{h - bottom}" stroke="#888"/>')
    out.append(f'<text x="16" y="{(top + h - bottom) / 2:.0f}" font-size="12" fill="#444" '
               f'transform="rotate(-90 16 {(top + h - bottom) / 2:.0f})" text-anchor="middle">NDVI, no unit</text>')
    for i, (pid, label, s, colour, dash) in enumerate(series):
        segs, cur = [], []
        for yr, v in zip(s["years"], s["values"]):
            if v is None:
                if cur:
                    segs.append(cur)
                cur = []
            else:
                cur.append((px(yr), py(v)))
        if cur:
            segs.append(cur)
        for seg in segs:
            pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in seg)
            out.append(f'<polyline points="{pts}" fill="none" stroke="{colour}" stroke-width="2.5" '
                       f'stroke-dasharray="{dash}"/>')
            for x, y in seg:
                out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3" fill="{colour}"/>')
        ly = h - bottom + 42 + i * 18
        out.append(f'<line x1="{left}" y1="{ly - 4}" x2="{left + 28}" y2="{ly - 4}" stroke="{colour}" '
                   f'stroke-width="2.5" stroke-dasharray="{dash}"/>')
        out.append(f'<text x="{left + 36}" y="{ly}" font-size="13" fill="#1a1a1a">{pid}: {label}</text>')
    out.append(f'<text x="{w - right}" y="{h - 10}" font-size="11" text-anchor="end" fill="#555">{credit_line}</text>')
    out.append("</svg>")
    return "\n".join(out) + "\n"


def image(item_row: dict, geoms: list[dict], focus: int, c: dict, path: Path) -> None:
    item = next(i for i in search_items(bbox_of(geoms, 0.002), int(item_row["date"][:4]))
                if i["id"] == item_row["scene_id"])
    g = geoms[focus]["coordinates"][0]
    cx = (min(x for x, _ in g) + max(x for x, _ in g)) / 2
    cy = (min(y for _, y in g) + max(y for _, y in g)) / 2
    box = [cx - 0.006, cy - 0.0055, cx + 0.006, cy + 0.0055]
    rgb, transform, crs = read_rgb(item, box, c)
    scale = 8
    img = Image.fromarray(rgb).resize((rgb.shape[1] * scale, rgb.shape[0] * scale), Image.NEAREST)
    d = ImageDraw.Draw(img)
    from rasterio.warp import transform_geom

    inv = ~transform
    for k, geom in enumerate(geoms):
        ring = transform_geom("EPSG:4326", crs, geom)["coordinates"][0]
        pts = [tuple(v * scale for v in inv * (x, y)) for x, y in ring]
        d.line(pts, fill=(255, 255, 0) if k == focus else (0, 255, 255), width=3 if k == focus else 2)
    cap = Image.new("RGB", (img.width, 44), (255, 255, 255))
    cd = ImageDraw.Draw(cap)
    cd.text((6, 4), f"{SENSOR[item_row['platform']]}, {item_row['date']}. Yellow: {['P-901', 'P-902'][focus]}. "
                    f"Cyan: {['P-901', 'P-902'][1 - focus]}.", fill=(0, 0, 0))
    cd.text((6, 22), credit(item_row["platform"]), fill=(60, 60, 60))
    out = Image.new("RGB", (img.width, img.height + cap.height), (255, 255, 255))
    out.paste(img, (0, 0))
    out.paste(cap, (0, img.height))
    out.save(path, optimize=True)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--refresh", action="store_true")
    a = ap.parse_args(argv)
    c = load_constants()
    feats = json.loads(PLOTS.read_text())["features"]
    ids = [f["properties"]["plot_id"] for f in feats]
    geoms = [f["geometry"] for f in feats]
    rows = read_all(geoms, c, a.refresh)
    comp = c["composite"]
    computed = date.today().isoformat()
    source = (f"Landsat Collection 2 Level-2 surface reflectance (USGS), Tier 1, Landsat 4 to 9, read from the "
              f"Microsoft Planetary Computer catalogue; annual median of scenes with at least "
              f"{int(comp['min_clear_fraction'] * 100)}% of the plot clear, at least {comp['min_observations_per_year']} "
              f"a year (docs/METHOD.md#vigour); computed {computed}")
    plots_out, summary = [], []
    for k, (pid, f) in enumerate(zip(ids, feats)):
        obs, sensors = defaultdict(list), defaultdict(lambda: defaultdict(int))
        for r in rows:
            v = r["values"][k]
            if v is not None:
                y = int(r["date"][:4])
                obs[y].append(v)
                sensors[str(y)][SENSOR[r["platform"]]] += 1
        series, counts = annual_series(obs, comp["first_year"], comp["last_year"], comp["min_observations_per_year"],
                                       source)
        n = sum(v is not None for v in series["values"])
        nulls = len(series["values"]) - n
        with_v = [y for y, v in zip(series["years"], series["values"]) if v is not None]
        print(f"{pid}: {n} years, {nulls} null, first {with_v[0]}, last {with_v[-1]}")
        summary.append(f"{pid} {n} years")
        plots_out.append({"plot_id": pid, "role": f["properties"]["role"], "geometry": f["geometry"],
                          "series": series, "clear_observations": counts,
                          "sensors_per_year": {y: dict(sorted(s.items())) for y, s in sorted(sensors.items())}})
    fixed = [r for r in rows if r["read_error"]]
    platforms = sorted({r["platform"] for r in rows})
    credit_all = ", ".join(SENSOR[p] for p in platforms) + " images courtesy of the U.S. Geological Survey"
    pair = {
        "fixture": False,
        "index": "NDVI",
        "method_ref": "docs/METHOD.md#vigour",
        "computed_on": computed,
        "plots": plots_out,
        "scenes_read": len(rows),
        "scenes_not_readable": len(fixed),
        "sources": [{"id": "landsat-c2-l2", "publisher": "U.S. Geological Survey",
                     "product": "Landsat Collection 2 Level-2 surface reflectance, Tier 1",
                     "fetched": f"{computed}, through {CATALOGUE}",
                     "terms": "USGS-authored data, in the public domain; may be used, transferred or reproduced "
                              "without copyright restriction; credit requested (https://www.usgs.gov/centers/eros/data-citation, read 2026-12-09)",
                     "credit_line": credit_all}],
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "pair.json").write_text(json.dumps(pair, indent=1, ensure_ascii=False) + "\n")
    (OUT / "scenes.json").write_text(json.dumps({"fixture": False, "plot_ids": ids, "scenes": rows}, indent=1) + "\n")
    labels = {"went_bare": "the plot that went bare", "neighbour": "its neighbour"}
    chart = [(p["plot_id"], labels[p["role"]], p["series"], col, dash)
             for p, col, dash in zip(plots_out, ("#b3261e", "#1b6e3a"), ("6 4", "none"))]
    (OUT / "vigour-pair.svg").write_text(svg_chart(chart, credit_all))

    # Images: the year P-901 was greenest, and the latest year; the clearest scene of each for both plots.
    bare = plots_out[0]["series"]
    peak = max((v, y) for y, v in zip(bare["years"], bare["values"]) if v is not None)[1]
    latest = max(y for y, v in zip(bare["years"], bare["values"]) if v is not None)
    for old in OUT.glob("P-9*.png"):
        old.unlink()
    for year in (peak, latest):
        both = [r for r in rows if r["date"].startswith(str(year)) and all(v is not None for v in r["values"])]
        best = min(both, key=lambda r: (r["cloud_cover_percent"] or 0, r["date"]))
        for k, pid in enumerate(ids):
            sensor = best["platform"].replace("-", "")
            image(best, geoms, k, c, OUT / f"{pid}-{year}-{sensor}.png")
            print(f"image {pid}-{year}-{sensor}.png from {best['scene_id']}")
    print(f"PAIR OK: {', '.join(summary)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
