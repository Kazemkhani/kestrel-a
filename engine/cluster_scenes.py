"""Read every Tier 1 Landsat scene over the Mezaira'a cluster once, and cache it.

Run: uv run python -m engine.cluster_scenes [--years 1984 2025] [--workers 8]

For each scene it reads QA_PIXEL, red and near infrared over the cluster box (engine/cluster.json),
on the scenes' shared 30 m grid, and stores the NDVI and the usable-pixel mask of
docs/METHOD.md#vigour (rule 2) in var/cluster/scenes/<scene id>.npz. Nothing is resampled: all scenes
over the box share one grid (checked, see engine/cluster.json), and a scene that does not is refused.
A scene already cached is not read again. var/ is never committed.
Last line: "SCENES OK: <n> cached, <m> new, <k> unreadable".
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from engine.vigour import CIRRUS_SENSORS, _gdal_env, _sign, load_constants, ndvi, reflectance, search_items, usable_mask

ROOT = Path(__file__).resolve().parents[1]
CLUSTER = ROOT / "engine" / "cluster.json"
CACHE = ROOT / "var" / "cluster" / "scenes"
NODATA = -32768  # stored NDVI x 10000 as int16; this value means no reading


def load_cluster() -> dict:
    return json.loads(CLUSTER.read_text(encoding="utf-8"))


def target_grid(cluster: dict) -> tuple[float, float, int, int]:
    """(x0, y1, width, height) of the cluster grid in the cluster CRS: the box's corners, snapped outward to
    whole cells whose edges lie on the Landsat pixel edges."""
    from rasterio.warp import transform

    w, s, e, n = cluster["bbox"]
    xs, ys = transform("EPSG:4326", cluster["crs"], [w, e, w, e], [s, s, n, n])
    cell = cluster["pixel_m"] * cluster["cell_pixels"]
    ph = cluster["grid_phase_m"]
    x0 = np.floor((min(xs) - ph) / cell) * cell + ph
    x1 = np.ceil((max(xs) - ph) / cell) * cell + ph
    y0 = np.floor((min(ys) - ph) / cell) * cell + ph
    y1 = np.ceil((max(ys) - ph) / cell) * cell + ph
    px = cluster["pixel_m"]
    return float(x0), float(y1), int(round((x1 - x0) / px)), int(round((y1 - y0) / px))


def read_scene(item: dict, grid: tuple, c: dict, cluster: dict) -> dict:
    import rasterio
    from rasterio.windows import Window

    x0, y1, width, height = grid
    arrays = {}
    with _gdal_env():
        for key in ("qa_pixel", "red", "nir08"):
            with rasterio.open(_sign(item["assets"][key]["href"])) as src:
                if str(src.crs) != cluster["crs"]:
                    raise ValueError(f"scene CRS {src.crs} is not {cluster['crs']}")
                col = (x0 - src.transform.c) / src.transform.a
                row = (y1 - src.transform.f) / src.transform.e
                if abs(col - round(col)) > 1e-6 or abs(row - round(row)) > 1e-6:
                    raise ValueError("scene grid not aligned with the cluster grid")
                win = Window(int(round(col)), int(round(row)), width, height)
                fill = 1 if key == "qa_pixel" else 0  # QA fill bit set; reflectance no-data
                arrays[key] = src.read(1, window=win, boundless=True, fill_value=fill)
    platform = item["properties"]["platform"]
    usable = usable_mask(arrays["qa_pixel"], arrays["red"], arrays["nir08"], c, has_cirrus=platform in CIRRUS_SENSORS)
    v = ndvi(reflectance(arrays["red"], c), reflectance(arrays["nir08"], c))
    stored = np.where(usable & np.isfinite(v), np.round(v * 10000), NODATA).astype("int16")
    return {"ndvi_x10000": stored, "usable": usable.astype("uint8")}


def cache_path(scene_id: str) -> Path:
    return CACHE / f"{scene_id}.npz"


def load_scene(scene_id: str) -> tuple[np.ndarray, np.ndarray]:
    with np.load(cache_path(scene_id)) as z:
        v = z["ndvi_x10000"].astype("float64") / 10000
        ok = z["usable"].astype(bool) & (z["ndvi_x10000"] != NODATA)
        v[~ok] = np.nan
        return v, ok


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--years", nargs=2, type=int)
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args(argv)
    c, cluster = load_constants(), load_cluster()
    comp = c["composite"]
    first, last = a.years or (comp["first_year"], comp["last_year"])
    grid = target_grid(cluster)
    CACHE.mkdir(parents=True, exist_ok=True)
    index_path = CACHE.parent / "scenes.json"
    index = json.loads(index_path.read_text()) if index_path.is_file() else {}
    items = []
    for year in range(first, last + 1):
        for attempt in range(3):
            try:
                items.extend(search_items(cluster["bbox"], year, comp["months"]))
                break
            except Exception as exc:  # noqa: BLE001
                if attempt == 2:
                    print(f"SEARCH FAIL {year}: {type(exc).__name__}: {exc}"[:200])
                time.sleep(3)
    todo = [i for i in items if not cache_path(i["id"]).is_file()]
    print(f"{len(items)} scenes in the catalogue for {first} to {last}; {len(todo)} to read", flush=True)
    t0, done = time.time(), [0]

    def one(item):
        row = {"date": item["properties"]["datetime"][:10], "platform": item["properties"]["platform"],
               "cloud_cover_percent": item["properties"].get("eo:cloud_cover"), "read_error": None}
        try:
            arrays = read_scene(item, grid, c, cluster)
            np.savez_compressed(cache_path(item["id"]), **arrays)
        except Exception as exc:  # a scene that cannot be read is recorded, never guessed
            row["read_error"] = f"{type(exc).__name__}: {exc}"[:200]
        done[0] += 1
        if done[0] % 50 == 0:
            print(f"  {done[0]}/{len(todo)} read, {time.time() - t0:.0f} s", flush=True)
        return item["id"], row

    with ThreadPoolExecutor(max_workers=a.workers) as pool:
        for sid, row in pool.map(one, todo):
            index[sid] = row
    for i in items:  # rows for scenes cached in an earlier run
        index.setdefault(i["id"], {"date": i["properties"]["datetime"][:10], "platform": i["properties"]["platform"],
                                   "cloud_cover_percent": i["properties"].get("eo:cloud_cover"), "read_error": None})
    index_path.write_text(json.dumps(dict(sorted(index.items())), indent=1))
    bad = sum(1 for r in index.values() if r["read_error"])
    print(f"grid: x0 {grid[0]}, y1 {grid[1]}, {grid[2]} x {grid[3]} pixels")
    print(f"SCENES OK: {len(index) - bad} cached, {len(todo)} new, {bad} unreadable")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
