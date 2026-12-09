"""Annual Landsat palm vigour (NDVI) for a polygon. Method: docs/METHOD.md#vigour.

Pure parts (tested without a network): reflectance, usable_mask, ndvi, scene_value, annual_series.
Network parts read Landsat Collection 2 Level-2 from the Microsoft Planetary Computer's public
STAC catalogue, anonymously: search_items, read_scene_values, read_rgb.

Every constant comes from engine/landsat_c2l2.json, which records where each was read.
Palm vigour is not a salt measurement, and it never says why a plot changed.
"""

from __future__ import annotations

import json
import statistics
import time
from pathlib import Path

import numpy as np

CONSTANTS = Path(__file__).with_name("landsat_c2l2.json")
STAC = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "landsat-c2-l2"
TOKEN_URL = f"https://planetarycomputer.microsoft.com/api/sas/v1/token/{COLLECTION}"
CIRRUS_SENSORS = ("landsat-8", "landsat-9")


# ---------- pure parts ----------

def load_constants(path: Path | None = None) -> dict:
    return json.loads((path or CONSTANTS).read_text(encoding="utf-8"))


def reflectance(dn: np.ndarray, c: dict) -> np.ndarray:
    r = c["reflectance"]
    out = dn.astype("float64") * r["scale"] + r["offset"]
    out[dn == r["nodata"]] = np.nan
    return out


def usable_mask(qa: np.ndarray, red_dn: np.ndarray, nir_dn: np.ndarray, c: dict, has_cirrus: bool) -> np.ndarray:
    bits = c["qa_pixel_bits"]
    qa = qa.astype("uint32")

    def bit(name: str) -> np.ndarray:
        return (qa >> bits[name]) & 1

    ok = (bit("clear") == 1) & (bit("fill") == 0) & (bit("dilated_cloud") == 0)
    ok &= (bit("cloud") == 0) & (bit("cloud_shadow") == 0)
    if has_cirrus:
        ok &= bit("cirrus") == 0
    red, nir = reflectance(red_dn, c), reflectance(nir_dn, c)
    with np.errstate(invalid="ignore"):
        ok &= (red > 0) & (red <= 1) & (nir > 0) & (nir <= 1)
    return ok


def ndvi(red: np.ndarray, nir: np.ndarray) -> np.ndarray:
    with np.errstate(invalid="ignore", divide="ignore"):
        return (nir - red) / (nir + red)


def scene_value(values: np.ndarray, usable: np.ndarray, inside: np.ndarray, min_clear_fraction: float):
    """Mean NDVI of the usable pixels inside the plot, or None if too few are usable."""
    n_inside = int(inside.sum())
    if n_inside == 0:
        return None
    good = inside & usable
    if good.sum() / n_inside < min_clear_fraction:
        return None
    return float(np.mean(values[good]))


def annual_series(observations: dict, first: int, last: int, min_obs: int, source: str) -> tuple[dict, dict]:
    """The annual median per year as a contract series, and the count of clear observations per year."""
    years = list(range(first, last + 1))
    values, counts, why = [], [], {}
    for y in years:
        obs = observations.get(y, [])
        counts.append(len(obs))
        if len(obs) >= min_obs:
            values.append(round(float(statistics.median(obs)), 4))
        else:
            values.append(None)
            why[str(y)] = f"{len(obs)} clear observations, fewer than the minimum of {min_obs}"
    series = {"years": years, "values": values, "kind": "measured", "unit": "NDVI, no unit", "source": source}
    if why:
        series["why_missing"] = why
    count_series = {"years": years, "values": counts, "kind": "measured",
                    "unit": "clear Landsat observations in the year", "source": source}
    return series, count_series


# ---------- network parts ----------

_token: dict = {}


def _sign(href: str) -> str:
    import httpx

    if not _token or _token["expires"] < time.time() + 300:
        t = httpx.get(TOKEN_URL, timeout=30).json()
        _token.update(token=t["token"], expires=time.time() + 45 * 60)
    return f"{href}?{_token['token']}"


def search_items(bbox: list[float], year: int, months: list[int] | None = None) -> list[dict]:
    """Tier 1 Landsat Collection 2 Level-2 items over bbox in one calendar year, oldest first."""
    import httpx

    body = {"collections": [COLLECTION], "bbox": bbox, "datetime": f"{year}-01-01/{year}-12-31", "limit": 250}
    items, url = [], f"{STAC}/search"
    while url:
        r = httpx.post(url, json=body, timeout=60)
        r.raise_for_status()
        d = r.json()
        items.extend(d["features"])
        nxt = next((ln for ln in d.get("links", []) if ln.get("rel") == "next"), None)
        url, body = (nxt["href"], nxt.get("body", body)) if nxt else (None, None)
    items = [i for i in items if i["id"].endswith("_T1")]
    if months:
        items = [i for i in items if int(i["properties"]["datetime"][5:7]) in months]
    return sorted(items, key=lambda i: i["properties"]["datetime"])


def _gdal_env():
    import rasterio

    return rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".TIF,.tif",
                        GDAL_HTTP_MAX_RETRY="4", GDAL_HTTP_RETRY_DELAY="2", VSI_CACHE="TRUE")


def _window(src, geoms_lonlat: list[dict], margin_m: float):
    from rasterio.warp import transform_geom
    from rasterio.windows import from_bounds

    local = [transform_geom("EPSG:4326", src.crs, g) for g in geoms_lonlat]
    xs = [x for g in local for ring in g["coordinates"] for x, _ in ring]
    ys = [y for g in local for ring in g["coordinates"] for _, y in ring]
    win = from_bounds(min(xs) - margin_m, min(ys) - margin_m, max(xs) + margin_m, max(ys) + margin_m, src.transform)
    win = win.round_offsets().round_lengths()
    return win, local


def read_scene_values(item: dict, geoms_lonlat: list[dict], c: dict) -> list:
    """One clear-observation value per polygon for this scene (None where the plot is not clear enough)."""
    import rasterio
    from rasterio.features import geometry_mask

    platform = item["properties"]["platform"]
    with _gdal_env():
        with rasterio.open(_sign(item["assets"]["qa_pixel"]["href"])) as qsrc:
            win, local = _window(qsrc, geoms_lonlat, 90)
            qa = qsrc.read(1, window=win, boundless=True, fill_value=1)
            transform = qsrc.window_transform(win)
        with rasterio.open(_sign(item["assets"]["red"]["href"])) as s:
            red_dn = s.read(1, window=win, boundless=True, fill_value=0)
        with rasterio.open(_sign(item["assets"]["nir08"]["href"])) as s:
            nir_dn = s.read(1, window=win, boundless=True, fill_value=0)
    usable = usable_mask(qa, red_dn, nir_dn, c, has_cirrus=platform in CIRRUS_SENSORS)
    values = ndvi(reflectance(red_dn, c), reflectance(nir_dn, c))
    out = []
    for g in local:
        inside = geometry_mask([g], out_shape=qa.shape, transform=transform, invert=True, all_touched=False)
        out.append(scene_value(values, usable, inside, c["composite"]["min_clear_fraction"]))
    return out


def read_rgb(item: dict, bbox_lonlat: list[float], c: dict, stretch_max: float = 0.4):
    """True-colour window over bbox, 8-bit, plus the window's transform and CRS (display stretch only)."""
    import rasterio

    box = {"type": "Polygon", "coordinates": [[[bbox_lonlat[0], bbox_lonlat[1]], [bbox_lonlat[2], bbox_lonlat[1]],
                                                [bbox_lonlat[2], bbox_lonlat[3]], [bbox_lonlat[0], bbox_lonlat[3]],
                                                [bbox_lonlat[0], bbox_lonlat[1]]]]}
    bands = []
    with _gdal_env():
        for key in ("red", "green", "blue"):
            with rasterio.open(_sign(item["assets"][key]["href"])) as s:
                win, _ = _window(s, [box], 0)
                bands.append(s.read(1, window=win, boundless=True, fill_value=0))
                transform, crs = s.window_transform(win), s.crs
    rgb = np.dstack([reflectance(b, c) for b in bands])
    img = np.clip(np.nan_to_num(rgb, nan=0.0) / stretch_max, 0, 1)
    return (img * 255).astype("uint8"), transform, crs
