"""Views for picking plots by eye: true colour and NDVI for two years over a search box.

Run: uv run python -m engine.pick_view --bbox W S E N --early 2000 --late 2025 [--out var/pick]

For each year it takes the scene with the least cloud over the box, and writes
<year>-rgb.png, <year>-ndvi.png and change.png (green where NDVI rose, magenta where it fell),
with a 500 m grid so a person can read positions off the image. Files go to var/ (never committed).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from engine.vigour import load_constants, ndvi, read_rgb, reflectance, search_items, _gdal_env, _sign


def clearest(bbox: list[float], year: int) -> dict:
    items = search_items(bbox, year)
    if not items:
        raise SystemExit(f"no items for {year}")
    return min(items, key=lambda i: i["properties"].get("eo:cloud_cover", 100))


def ndvi_window(item: dict, bbox: list[float], c: dict) -> np.ndarray:
    import rasterio

    from engine.vigour import _window

    box = {"type": "Polygon", "coordinates": [[[bbox[0], bbox[1]], [bbox[2], bbox[1]], [bbox[2], bbox[3]],
                                                [bbox[0], bbox[3]], [bbox[0], bbox[1]]]]}
    out = {}
    with _gdal_env():
        for key in ("red", "nir08"):
            with rasterio.open(_sign(item["assets"][key]["href"])) as s:
                win, _ = _window(s, [box], 0)
                out[key] = reflectance(s.read(1, window=win, boundless=True, fill_value=0), c)
    return ndvi(out["red"], out["nir08"])


def grid(img: Image.Image, bbox: list[float], step_deg: float = 0.005) -> Image.Image:
    img = img.convert("RGB").resize((img.width * 4, img.height * 4), Image.NEAREST)
    d = ImageDraw.Draw(img)
    w, s, e, n = bbox
    lon = w - (w % step_deg) + step_deg
    while lon < e:
        x = (lon - w) / (e - w) * img.width
        d.line([(x, 0), (x, img.height)], fill=(255, 255, 0), width=1)
        d.text((x + 2, 2), f"{lon:.3f}", fill=(255, 255, 0))
        lon += step_deg
    lat = s - (s % step_deg) + step_deg
    while lat < n:
        y = (n - lat) / (n - s) * img.height
        d.line([(0, y), (img.width, y)], fill=(255, 255, 0), width=1)
        d.text((2, y + 2), f"{lat:.3f}", fill=(255, 255, 0))
        lat += step_deg
    return img


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bbox", nargs=4, type=float, required=True)
    ap.add_argument("--early", type=int, required=True)
    ap.add_argument("--late", type=int, required=True)
    ap.add_argument("--out", default="var/pick")
    a = ap.parse_args(argv)
    c, out = load_constants(), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    nd = {}
    used = {}
    for year in (a.early, a.late):
        item = clearest(a.bbox, year)
        used[year] = item["id"]
        rgb, _, _ = read_rgb(item, a.bbox, c)
        grid(Image.fromarray(rgb), a.bbox).save(out / f"{year}-rgb.png")
        v = ndvi_window(item, a.bbox, c)
        nd[year] = v
        grid(Image.fromarray((np.clip(np.nan_to_num(v), 0, 0.6) / 0.6 * 255).astype("uint8")), a.bbox).save(
            out / f"{year}-ndvi.png")
    h = min(nd[a.early].shape[0], nd[a.late].shape[0])
    w = min(nd[a.early].shape[1], nd[a.late].shape[1])
    diff = np.nan_to_num(nd[a.late][:h, :w] - nd[a.early][:h, :w])
    rgb = np.zeros((h, w, 3), "uint8")
    rgb[..., 1] = (np.clip(diff, 0, 0.4) / 0.4 * 255).astype("uint8")
    rgb[..., 0] = rgb[..., 2] = (np.clip(-diff, 0, 0.4) / 0.4 * 255).astype("uint8")
    grid(Image.fromarray(rgb), a.bbox).save(out / "change.png")
    (out / "scenes.json").write_text(json.dumps(used, indent=2))
    print(f"PICK VIEW OK: {used}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
