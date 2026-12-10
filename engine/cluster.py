"""The Liwa farm map for the Mezaira'a cluster: cells, forty years of palm vigour, labels and the desk backtest.

Run, after `uv run python -m engine.cluster_scenes` has cached the scenes:
    uv run python -m engine.cluster [--images]

Reads the cached Landsat scenes (var/cluster/), the reference sand (engine/reference_sand.geojson) and
ESA WorldCover 2021 (cached in var/cluster/ on first use), and writes the cluster bundle into cluster/:
meta.json, place.json, vigour.json, evidence.json, summary.json (contract v1 shapes, fixture false).
--images also writes the two true-colour backgrounds of the map page (network).
Method: docs/METHOD.md#cluster, #labels, #backtest. Results in words: docs/BACKTEST.md.
Last line: "CLUSTER OK: <n> cells, <years>, labels <rule>, lost <a>, slipping <b>".
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

from engine import labels as L
from engine.cluster_scenes import CACHE, load_cluster, load_scene, target_grid
from engine.vigour import annual_series, load_constants

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "cluster"
SAND = ROOT / "engine" / "reference_sand.geojson"
WC_CACHE = ROOT / "var" / "cluster" / "worldcover-2021.npz"
WC_URL = ("https://ai4edataeuwest.blob.core.windows.net/esa-worldcover/v200/2021/map/"
          "ESA_WorldCover_10m_2021_v200_N21E051_Map.tif")
UAE = timezone(timedelta(hours=4))
SENSOR = {"landsat-4": "Landsat 4", "landsat-5": "Landsat 5", "landsat-7": "Landsat 7",
          "landsat-8": "Landsat 8", "landsat-9": "Landsat 9"}
CATALOGUE = "https://planetarycomputer.microsoft.com/api/stac/v1/collections/landsat-c2-l2"
LANDSAT_TERMS = ("USGS-authored data, in the public domain; may be used, transferred or reproduced without "
                 "copyright restriction; credit requested (https://www.usgs.gov/centers/eros/data-citation, read 2026-12-09)")
WC_CREDIT = ("© ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by "
             "ESA WorldCover consortium")
WC_TERMS = ("CC BY 4.0 (catalogue licence field 'CC-BY-4.0', "
            "https://planetarycomputer.microsoft.com/api/stac/v1/collections/esa-worldcover, read 2026-12-10); "
            "credit line as asked on https://esa-worldcover.org/en/data-access (read 2026-12-10); "
            "dataset DOI 10.5281/zenodo.7254221")
BACKGROUND_YEARS = (2000, 2025)


def num(value, unit: str, kind: str, source: str, assumption: str | None = None, **extra) -> dict:
    out = {"value": value, "unit": unit, "kind": kind, "source": source}
    if assumption:
        out["assumption"] = assumption
    out.update(extra)
    return out


def git_short(path: str | None = None) -> str:
    cmd = ["git", "log", "-1", "--format=%h"] + (["--", path] if path else [])
    try:
        return subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip() or "unknown"
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def git_commit_time(ref: str) -> str:
    try:
        return subprocess.run(["git", "show", "-s", "--format=%cI", ref], cwd=ROOT, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


# ---------- grid helpers (pure) ----------

def cell_blocks(a: np.ndarray, k: int) -> np.ndarray:
    """(H, W) -> (H/k, W/k, k*k): the k x k pixels of each cell."""
    h, w = a.shape
    return a.reshape(h // k, k, w // k, k).swapaxes(1, 2).reshape(h // k, w // k, k * k)


def had_cover(med: np.ndarray, bare: np.ndarray, step: float, run: int = L.VEGETATED_RUN) -> np.ndarray:
    """Per pixel: vegetated (more than two sand steps above bare) in `run` consecutive years at some time.
    med is (years, H, W) with NaN for no value; bare is (years,)."""
    veg = np.nan_to_num(med - bare[:, None, None], nan=-1.0) > 2 * step
    count = np.zeros(med.shape[1:], int)
    best = np.zeros(med.shape[1:], int)
    for k in range(med.shape[0]):
        count = np.where(veg[k], count + 1, 0)
        best = np.maximum(best, count)
    return best >= run


def order_cells(rows: list[int], cols: list[int]) -> list[int]:
    """Indices in id order: north to south (row), then west to east (column)."""
    return sorted(range(len(rows)), key=lambda i: (rows[i], cols[i]))


# ---------- reading ----------

def scenes_by_year() -> tuple[dict[int, list[str]], dict, int]:
    index = json.loads((CACHE.parent / "scenes.json").read_text())
    by_year: dict[int, list[str]] = defaultdict(list)
    for sid, row in sorted(index.items()):
        if not row["read_error"]:
            by_year[int(row["date"][:4])].append(sid)
    left_out = sum(1 for r in index.values() if r["read_error"])
    return by_year, index, left_out


def pixel_centres_lonlat(cluster: dict, grid: tuple) -> tuple[np.ndarray, np.ndarray]:
    from rasterio.warp import transform

    x0, y1, w, h = grid
    px = cluster["pixel_m"]
    xs, ys = np.meshgrid(x0 + (np.arange(w) + 0.5) * px, y1 - (np.arange(h) + 0.5) * px)
    lon, lat = transform(cluster["crs"], "EPSG:4326", xs.ravel().tolist(), ys.ravel().tolist())
    return np.array(lon).reshape(h, w), np.array(lat).reshape(h, w)


def sand_mask(lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    m = np.zeros(lon.shape, bool)
    for f in json.loads(SAND.read_text())["features"]:
        ring = f["geometry"]["coordinates"][0]
        w, e = min(x for x, _ in ring), max(x for x, _ in ring)
        s, n = min(y for _, y in ring), max(y for _, y in ring)
        m |= (lon >= w) & (lon <= e) & (lat >= s) & (lat <= n)
    return m


def worldcover(cluster: dict) -> tuple[np.ndarray, object]:
    """WorldCover 2021 classes over the cluster box (cached), and the window's transform."""
    from affine import Affine

    if WC_CACHE.is_file():
        z = np.load(WC_CACHE)
        return z["classes"], Affine(*z["transform"][:6])
    import rasterio
    from rasterio.windows import from_bounds

    from engine.vigour import _gdal_env

    import httpx

    token = httpx.get("https://planetarycomputer.microsoft.com/api/sas/v1/token/esa-worldcover", timeout=30).json()["token"]
    w, s, e, n = cluster["bbox"]
    with _gdal_env():
        with rasterio.open(f"{WC_URL}?{token}") as src:
            win = from_bounds(w - 0.002, s - 0.002, e + 0.002, n + 0.002, src.transform).round_offsets().round_lengths()
            classes = src.read(1, window=win)
            tr = src.window_transform(win)
    np.savez_compressed(WC_CACHE, classes=classes, transform=np.array(list(tr)))
    return classes, tr


def worldcover_shares(classes: np.ndarray, tr, polygons: list[dict]) -> list[dict]:
    from rasterio.features import rasterize

    ids = rasterize([(p, i + 1) for i, p in enumerate(polygons)], out_shape=classes.shape, transform=tr,
                    fill=0, dtype="int32")
    out = []
    for i in range(len(polygons)):
        c = classes[ids == i + 1]
        n = max(len(c), 1)
        out.append({"tree_or_crop": float(np.isin(c, (10, 40)).sum() / n), "bare": float((c == 60).sum() / n),
                    "built": float((c == 50).sum() / n), "pixels": int(len(c))})
    return out


# ---------- the build ----------

def build(images: bool) -> int:
    c, cluster = load_constants(), load_cluster()
    comp = c["composite"]
    grid = target_grid(cluster)
    x0, y1, w, h = grid
    k, px = cluster["cell_pixels"], cluster["pixel_m"]
    years = list(range(comp["first_year"], comp["last_year"] + 1))
    by_year, index, left_out = scenes_by_year()
    min_obs, min_frac = comp["min_observations_per_year"], comp["min_clear_fraction"]

    # Per-scene cell values and per-pixel annual medians, in one pass over the cache.
    med = np.full((len(years), h, w), np.nan)
    hc, wc = h // k, w // k
    cell_obs: dict[int, list[np.ndarray]] = defaultdict(list)
    sensors: dict[int, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    for yi, year in enumerate(years):
        stack = []
        for sid in by_year.get(year, []):
            v, ok = load_scene(sid)
            stack.append(v)
            blocks_v, blocks_ok = cell_blocks(v, k), cell_blocks(ok, k)
            n_ok = blocks_ok.sum(axis=2)
            with np.errstate(invalid="ignore"):
                mean = np.where(n_ok >= min_frac * k * k, np.nansum(blocks_v, axis=2) / np.maximum(n_ok, 1), np.nan)
            cell_obs[year].append(mean)
            sensors[year][SENSOR[index[sid]["platform"]]] += 1
        if stack:
            s = np.stack(stack)
            cnt = np.isfinite(s).sum(axis=0)
            with np.errstate(all="ignore"):
                m = np.nanmedian(s, axis=0)
            m[cnt < min_obs] = np.nan
            med[yi] = m

    # Reference sand: per-year bare-sand level (95th percentile) and the sand step.
    lon, lat = pixel_centres_lonlat(cluster, grid)
    sm = sand_mask(lon, lat)
    bare_p95, sand_p50 = [], []
    for yi in range(len(years)):
        vals = med[yi][sm]
        vals = vals[np.isfinite(vals)]
        bare_p95.append(round(float(np.percentile(vals, 95)), 4) if len(vals) else None)
        sand_p50.append(round(float(np.percentile(vals, 50)), 4) if len(vals) else None)
    step = round(L.sand_step(years, sand_p50), 4)
    bare = {y: b for y, b in zip(years, bare_p95) if b is not None}
    bare_arr = np.array([np.nan if b is None else b for b in bare_p95])

    # Cells: at least 5 of 9 pixels once had palm cover.
    cover = cell_blocks(had_cover(med, bare_arr, step), k).sum(axis=2)
    sel_r, sel_c = np.nonzero(cover >= 5)
    order = order_cells(sel_r.tolist(), sel_c.tolist())
    sel_r, sel_c = sel_r[order], sel_c[order]
    n = len(sel_r)

    from rasterio.warp import transform

    cell_m = k * px
    polys_ll, polys_cells = [], []
    for r, col in zip(sel_r, sel_c):
        cx0, cy1 = x0 + col * cell_m, y1 - r * cell_m
        xs = [cx0, cx0 + cell_m, cx0 + cell_m, cx0, cx0]
        ys = [cy1 - cell_m, cy1 - cell_m, cy1, cy1, cy1 - cell_m]
        lo, la = transform(cluster["crs"], "EPSG:4326", xs, ys)
        polys_ll.append({"type": "Polygon", "coordinates": [[[round(a, 6), round(b, 6)] for a, b in zip(lo, la)]]})

    source = (f"Landsat Collection 2 Level-2 surface reflectance (USGS), Tier 1, Landsat 4 to 9, read from the "
              f"Microsoft Planetary Computer catalogue; annual median of scenes with at least "
              f"{int(min_frac * 100)}% of the cell's 9 pixels clear, at least {min_obs} a year "
              f"(docs/METHOD.md#vigour, #cluster)")
    ids = [f"C-{i + 1:03d}" for i in range(n)]
    series_all, labels_all, outcomes = [], [], {name: [] for name in L.RULES}
    for i, (r, col) in enumerate(zip(sel_r, sel_c)):
        obs = {y: [float(a[r, col]) for a in cell_obs[y] if np.isfinite(a[r, col])] for y in years}
        series, counts = annual_series(obs, years[0], years[-1], min_obs, source)
        series_all.append((series, counts))
        lab = L.label(years, series["values"], bare, step)
        labels_all.append(lab)
        for name, rule in L.RULES.items():
            outcomes[name].append(score_cell(years, series["values"], bare, step, rule, ids[i]))

    # WorldCover 2021 check.
    classes, wtr = worldcover(cluster)
    shares = worldcover_shares(classes, wtr, polys_ll)
    states_2021 = [L.state_at(2021, L.excess(years, s["values"], bare), step)[0] for s, _ in series_all]

    write_bundle(cluster, c, years, ids, sel_r, sel_c, polys_ll, series_all, labels_all, outcomes, shares,
                 states_2021, bare_p95, sand_p50, step, sm, by_year, index, left_out, sensors)
    if images:
        write_backgrounds(cluster, grid, c, by_year, index)
    states = [lb["state"] for lb in labels_all]
    print(f"cells: {n} ({n * cell_m * cell_m / 1e6:.2f} km2) of {hc * wc} in the grid; sand step {step}")
    print(f"CLUSTER OK: {n} cells, {years[0]} to {years[-1]}, labels {L.RULE_VERSION}, lost {states.count('lost')}, "
          f"slipping {states.count('slipping')}")
    return 0


def score_cell(years, values, bare, step, rule, cid) -> dict:
    out = L.score_cell(years, values, bare, step, rule)
    out["cell_id"] = cid
    return out


def write_bundle(cluster, c, years, ids, sel_r, sel_c, polys_ll, series_all, labels_all, outcomes, shares,
                 states_2021, bare_p95, sand_p50, step, sm, by_year, index, left_out, sensors) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    k, px = cluster["cell_pixels"], cluster["pixel_m"]
    cell_m = k * px
    today = datetime.now(UAE).date().isoformat()
    used = sorted({index[s]["platform"] for ss in by_year.values() for s in ss})
    landsat_credit = ", ".join(SENSOR[p] for p in used) + " images courtesy of the U.S. Geological Survey"
    rule_commit = git_short("engine/labels.py")
    sand_src = ("95th percentile of the annual vigour of the reference sand pixels (engine/reference_sand.geojson, "
                f"{int(sm.sum())} pixels), same composites as the cells (docs/METHOD.md#labels)")
    n_scenes = sum(len(v) for v in by_year.values())

    meta = {"fixture": False, "contract_version": "1", "product": "saqi", "bundle": "mezairaa-cluster",
            "built_at": today, "commit": git_short("engine/"), "period": {"from": years[0], "to": years[-1]},
            "scenes_used": n_scenes, "scenes_left_out": left_out,
            "scenes_left_out_why": "on another pixel grid (path 160, EPSG:32640); nothing is resampled",
            "sources": [
                {"id": "landsat-c2-l2", "publisher": "U.S. Geological Survey",
                 "product": "Landsat Collection 2 Level-2 surface reflectance, Tier 1",
                 "fetched": f"2026-12-10, through {CATALOGUE}", "terms": LANDSAT_TERMS, "credit_line": landsat_credit},
                {"id": "esa-worldcover-2021", "publisher": "European Space Agency, WorldCover consortium",
                 "product": "ESA WorldCover 10 m 2021 v200 (used as a check only)",
                 "fetched": "2026-12-10, through https://planetarycomputer.microsoft.com/api/stac/v1/collections/esa-worldcover",
                 "terms": WC_TERMS, "credit_line": WC_CREDIT}],
            "not_used": [{"id": "openstreetmap", "why": "the public Overpass service refused the query on 2026-12-10; "
                          "not worked around"}]}

    place = {"fixture": False,
             "cluster": {"name_en": cluster["name_en"], "name_ar": cluster["name_ar"],
                         "name_ar_note": cluster["name_ar_note"], "bbox": cluster["bbox"]},
             "grid": {"crs": cluster["crs"], "x0": target_grid(cluster)[0], "y1": target_grid(cluster)[1],
                      "pixel_m": px, "cell_m": cell_m, "rows": target_grid(cluster)[3] // k,
                      "cols": target_grid(cluster)[2] // k},
             "unit_note": ("Cells of 90 m on the Landsat pixel grid, not drawn plot outlines. A cell is not a farm: "
                           "one plot can span several cells. Ids are anonymous (docs/METHOD.md#cluster)."),
             "plots": [], "credit_line": landsat_credit}
    area = num(cell_m * cell_m, "square metres", "simulated", "Saqi cluster grid (engine/cluster.py)",
               "a cell is a 90 m square on the Landsat 30 m pixel grid")
    for cid, r, col, poly, wc in zip(ids, sel_r, sel_c, polys_ll, shares):
        place["plots"].append({"plot_id": cid, "row": int(r), "col": int(col), "geometry": poly, "area_m2": area,
                               "farm_code": None, "location_public": True,
                               "worldcover_2021_share": {"tree_or_crop": round(wc["tree_or_crop"], 3),
                                                         "bare": round(wc["bare"], 3), "built": round(wc["built"], 3)}})
    place["plots_are"] = "cells"

    vig = {"fixture": False, "index": "NDVI", "method_ref": "docs/METHOD.md#vigour",
           "label_method_ref": "docs/METHOD.md#labels", "rule_version": L.RULE_VERSION,
           "rule_commit": rule_commit,
           "screen_line": "Palm vigour from Landsat (satellite), not a salt measurement",
           "bare_sand_level": {"years": years, "values": bare_p95, "kind": "measured", "unit": "NDVI, no unit",
                               "source": sand_src,
                               **({"why_missing": {str(y): "no reference sand pixel had 4 clear views that year"
                                                   for y, v in zip(years, bare_p95) if v is None}}
                                  if None in bare_p95 else {})},
           "sand_step": num(step, "NDVI, no unit", "measured",
                            "largest change of the reference sand's median vigour between consecutive years, "
                            "1986 to 2025 (docs/METHOD.md#labels)"),
           "sensors_per_year": {str(y): dict(sorted(s.items())) for y, s in sorted(sensors.items())},
           "plots": []}
    for cid, (series, counts), lab in zip(ids, series_all, labels_all):
        vig["plots"].append({"plot_id": cid, "series": series, "clear_observations": counts,
                             "label": {"state": lab["state"], "since_year": lab["since_year"],
                                       "rule_version": lab["rule_version"], "reason": lab["reason"]}})

    states = [lb["state"] for lb in labels_all]
    lost_years = [lb["since_year"] for lb in labels_all if lb["state"] == "lost"]
    rule_assumption = ("labels from Saqi's written rule v1-desk on measured Landsat vigour "
                       "(docs/METHOD.md#labels); a cell is a 90 m square, not a farm")
    label_src = f"engine/cluster.py with engine/labels.py at {rule_commit}, on {sum(len(v) for v in by_year.values())} Landsat scenes, 1986 to 2025"

    def count(v, unit, ref):
        return num(v, unit, "simulated", label_src, rule_assumption, evidence_ref=ref)

    agree = agreement(states_2021, shares)
    bt = {name: L.summarise(outs) for name, outs in outcomes.items()}

    def block(name):
        s = bt[name]
        unit = "cells"
        src = f"desk backtest of rule '{name}' on every cell (engine/labels.py at {rule_commit})"
        asum = ("scored on all cells with the rule fixed before any cell was labelled; not the pre-registered "
                "split-half backtest of WP-07")
        out = {kk: num(v, unit, "simulated", src, asum) for kk, v in s["counts"].items()}
        lead_src = src + "; lead = lost year minus the first year the flag fired"
        out["lead_years_median"] = num(s["lead_years_median"], "years", "simulated", lead_src, asum,
                                       **({} if s["lead_years_median"] is not None else
                                          {"why_missing": "no lost cell was caught by this rule"}))
        out["lead_years_range"] = s["lead_years_range"]
        out["lead_years_all"] = s["lead_years"]
        out["lead_years_final_run_median"] = num(
            s["lead_years_final_run_median"], "years", "simulated",
            src + "; lead counted from the start of the unbroken run of flags that reaches the year before the loss",
            asum, **({} if s["lead_years_final_run_median"] is not None else
                     {"why_missing": "no caught cell had the flag on in the year before its loss"}))
        out["lead_years_final_run_range"] = s["lead_years_final_run_range"]
        out["caught_with_flag_on_year_before"] = num(s["caught_with_flag_on_year_before"], unit, "simulated", src, asum)
        return out

    evidence = {
        "fixture": False,
        "backtest": {
            "version": "desk v1, not pre-registered",
            "rule_commit": rule_commit, "rule_committed_at": git_commit_time(rule_commit),
            "run_on": today,
            "split": "none: every cell scored; the rule was not tuned on any outcome",
            "rules": {name: block(name) for name in L.RULES},
            "per_cell": {o["cell_id"]: {kk: v for kk, v in o.items() if kk not in ("cell_id", "state", "since_year")}
                         for o in outcomes["slipping_v1"]},
            "worldcover_2021_agreement": agree,
            "write_up": "docs/BACKTEST.md"},
        "bucket_tests": [], "well_readings": [], "follow_runs": [], "confirmations": [],
        "cautions": [
            "A fall in palm vigour is not proof of salt: the owner may have stopped watering, removed palms, or lost them to a pest. The satellite cannot say why.",
            "Cells are 90 m squares, not plots: a cell can mix palms, sand, houses and roads, and one plot can span several cells.",
            "The sensors changed (Landsat 5, 7, 8, 9) and Landsat 7 images after 2003 have stripes; the bare-sand level is taken per year to follow the changes, and a change smaller than the sand step is not read as real.",
            "A cell cleared for a building, a road or a new planting pattern looks like a lost cell; no cell has been checked on the ground.",
            "This is the desk version: the rule was fixed before any cell was labelled, but it was not tuned on one half and tested once on the other, as the pre-registered backtest (WP-07) will be.",
            "The sand step is taken from the whole 1986 to 2025 record, which a person in an earlier year could not have known."],
        "tested_on": (f"Desk test on {len(states)} cells of the Mezaira'a cluster, Landsat 1986 to 2025, run on {today}; "
                      "no field check yet.")}

    lost_hist = {y: lost_years.count(y) for y in years}
    summary = {"fixture": False, "bundle": "mezairaa-cluster", "headlines": [
        dict(count(len(states), "cells of 90 m on the map", "backtest.per_cell"), id="cells"),
        dict(count(round(len(states) * cell_m * cell_m / 1e6, 2), "square kilometres covered by the cells",
                   "backtest.per_cell"), id="cells_area_km2"),
        dict(count(states.count("lost"), "cells lost by 2025", "backtest.rules.slipping_v1"), id="lost_2025"),
        dict(count(states.count("slipping"), "cells slipping in 2025", "backtest.rules.slipping_v1.still_slipping"),
             id="slipping_2025"),
        dict(count(states.count("steady"), "cells steady in 2025", "backtest.rules.slipping_v1"), id="steady_2025"),
        dict(count(states.count("not_enough_data"), "cells with no label in 2025", "backtest.rules.slipping_v1.no_label"),
             id="no_label_2025")],
        "lost_by_year": {"years": years, "values": [lost_hist[y] for y in years], "kind": "simulated",
                         "unit": "cells whose lost year (first year of the final run of bare years) is this year",
                         "source": label_src, "assumption": rule_assumption},
        "backtest_headline": {
            "caught": bt["slipping_v1"]["counts"]["caught"], "missed": bt["slipping_v1"]["counts"]["missed"],
            "not_testable": bt["slipping_v1"]["counts"]["not_testable"],
            "false_alarm": bt["slipping_v1"]["counts"]["false_alarm"],
            "lead_years_median": bt["slipping_v1"]["lead_years_median"],
            "lead_years_range": bt["slipping_v1"]["lead_years_range"],
            "evidence_ref": "backtest.rules.slipping_v1", "kind": "simulated",
            "assumption": "desk version, rule fixed before labelling, not split-half tested"}}

    for name, data in (("meta.json", meta), ("place.json", place), ("vigour.json", vig),
                       ("evidence.json", evidence), ("summary.json", summary)):
        (OUT / name).write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n",
                                encoding="utf-8")


def agreement(states_2021: list[str], shares: list[dict]) -> dict:
    """How often WorldCover 2021 agrees with our 2021 state: steady cells mostly tree or cropland,
    lost cells mostly bare."""
    def frac(state, key, at_least):
        idx = [i for i, s in enumerate(states_2021) if s == state]
        hit = sum(1 for i in idx if shares[i][key] >= at_least)
        return {"cells": len(idx), "agree": hit}

    return {"steady_2021_with_at_least_a_third_tree_or_crop": frac("steady", "tree_or_crop", 1 / 3),
            "slipping_2021_with_at_least_a_third_tree_or_crop": frac("slipping", "tree_or_crop", 1 / 3),
            "lost_2021_with_at_least_two_thirds_bare": frac("lost", "bare", 2 / 3),
            "note": "WorldCover 2021 is an independent product (Sentinel-1 and 2, 10 m); agreement is a check, not a proof"}


def write_backgrounds(cluster, grid, c, by_year, index) -> None:
    """True-colour images of the cluster for the map page, from the clearest scene of each background year."""
    import rasterio
    from PIL import Image
    from rasterio.windows import Window

    from engine.vigour import _gdal_env, _sign, reflectance, search_items

    x0, y1, w, h = grid
    credits = {}
    for year in BACKGROUND_YEARS:
        items = {i["id"]: i for i in search_items(cluster["bbox"], year)}
        cands = [s for s in by_year[year] if s in items and index[s]["platform"] != "landsat-7"]
        best = min(cands, key=lambda s: (index[s]["cloud_cover_percent"] or 0, s))
        bands = []
        with _gdal_env():
            for key in ("red", "green", "blue"):
                with rasterio.open(_sign(items[best]["assets"][key]["href"])) as src:
                    col = round((x0 - src.transform.c) / src.transform.a)
                    row = round((y1 - src.transform.f) / src.transform.e)
                    bands.append(src.read(1, window=Window(col, row, w, h), boundless=True, fill_value=0))
        rgb = np.dstack([reflectance(b, c) for b in bands])
        img = (np.clip(np.nan_to_num(rgb, nan=0.0) / 0.4, 0, 1) * 255).astype("uint8")
        Image.fromarray(img).save(OUT / f"background-{year}.png", optimize=True)
        credits[str(year)] = {"scene_id": best, "date": index[best]["date"],
                              "credit_line": f"{SENSOR[index[best]['platform']]} image courtesy of the U.S. Geological Survey"}
    (OUT / "backgrounds.json").write_text(json.dumps({"fixture": False, "images": credits,
                                                      "stretch": "reflectance 0 to 0.4 mapped to 0 to 255, display only"},
                                                     sort_keys=True, indent=1) + "\n", encoding="utf-8")


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", action="store_true")
    a = ap.parse_args(argv)
    return build(a.images)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
