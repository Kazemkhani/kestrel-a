"""Today's weather for a farm, from the Open-Meteo forecast API (free, no key).

One call per farm and day gives, per UAE calendar day from 7 days back to 7 days ahead:
- et0_mm: daily `et0_fao_evapotranspiration` (FAO-56 Penman-Monteith reference evapotranspiration, mm)
- rhmin_pct: the lowest hourly `relative_humidity_2m` of the day (%)
- wind10_mean_ms: the mean hourly `wind_speed_10m` of the day (m/s)
Variable names and units were read on https://open-meteo.com/en/docs on 10 December 2026
(engine/constants.json: et0_variable, humidity_and_wind_variables).

Privacy: the farm's point is rounded to 0.01 degree (about 1 km) before it leaves the machine.
The weather grid is coarser than that, so nothing is lost.

Recordings: every live response is saved under var/weather/ (gitignored). OFFLINE=1 reads only
recordings (var/weather/ first, then the committed fixtures/weather/), never the network.
A recording is used only if it was fetched on the line's day or the day before; the calculator
checks that again and refuses a stale forecast.

When a live call fails, that farm waits RETRY_AFTER_SECONDS before the next live try (in memory, per
process), so an Open-Meteo outage costs one 20-second wait, not one per request.
"""

from __future__ import annotations

import json
import os
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LIVE_DIR = ROOT / "var" / "weather"
FIXTURE_DIR = ROOT / "fixtures" / "weather"
URL = "https://api.open-meteo.com/v1/forecast"
UAE = timezone(timedelta(hours=4))
PAST_DAYS = 7
FORECAST_DAYS = 8
CREDIT = "Weather data by Open-Meteo.com (CC BY 4.0)"
RETRY_AFTER_SECONDS = 600

_last_failure: dict[str, float] = {}  # farm id -> time.monotonic() of its last failed live call


class WeatherUnavailable(RuntimeError):
    pass


def rounded_point(lon: float, lat: float) -> tuple[float, float]:
    return round(float(lon), 2), round(float(lat), 2)


def params(lon: float, lat: float) -> dict:
    rlon, rlat = rounded_point(lon, lat)
    return {
        "latitude": rlat,
        "longitude": rlon,
        "daily": "et0_fao_evapotranspiration",
        "hourly": "relative_humidity_2m,wind_speed_10m",
        "wind_speed_unit": "ms",
        "timezone": "Asia/Dubai",
        "past_days": PAST_DAYS,
        "forecast_days": FORECAST_DAYS,
    }


def summarise(raw: dict) -> dict[str, dict]:
    """Per-day values from one raw Open-Meteo response. Days with any gap keep None for that value."""
    days: dict[str, dict] = {}
    daily = raw.get("daily", {})
    for d, et0 in zip(daily.get("time", []), daily.get("et0_fao_evapotranspiration", [])):
        days[d] = {"et0_mm": et0, "rhmin_pct": None, "wind10_mean_ms": None}
    hourly = raw.get("hourly", {})
    by_day: dict[str, dict[str, list]] = {}
    for t, rh, ws in zip(hourly.get("time", []), hourly.get("relative_humidity_2m", []),
                         hourly.get("wind_speed_10m", [])):
        slot = by_day.setdefault(t[:10], {"rh": [], "ws": []})
        slot["rh"].append(rh)
        slot["ws"].append(ws)
    for d, slot in by_day.items():
        if d not in days:
            continue
        rh, ws = slot["rh"], slot["ws"]
        if len(rh) == 24 and all(x is not None for x in rh):
            days[d]["rhmin_pct"] = min(rh)
        if len(ws) == 24 and all(x is not None for x in ws):
            days[d]["wind10_mean_ms"] = round(sum(ws) / 24, 3)
    return days


def record_name(farm_id: str, fetched_on: str) -> str:
    return f"open-meteo-{farm_id}-{fetched_on}.json"


def _wrap(raw: dict, farm_id: str, lon: float, lat: float, fetched_at: str) -> dict:
    rlon, rlat = rounded_point(lon, lat)
    return {
        "farm_id": farm_id,
        "fetched_at": fetched_at,
        "request": {"url": URL, "params": params(lon, lat)},
        "point_sent": [rlon, rlat],
        "grid_point_used": [raw.get("longitude"), raw.get("latitude")],
        "units": {"daily": raw.get("daily_units", {}), "hourly": raw.get("hourly_units", {})},
        "credit_line": CREDIT,
        "raw": raw,
    }


def fetch_live(farm_id: str, lon: float, lat: float, now: datetime | None = None) -> dict:
    import httpx  # only the live path needs the network library

    now = now or datetime.now(UAE)
    try:
        r = httpx.get(URL, params=params(lon, lat), timeout=20)
        r.raise_for_status()
        raw = r.json()
    except Exception as exc:  # any network or decoding failure means no weather, never a guess
        raise WeatherUnavailable(f"Open-Meteo did not answer: {exc.__class__.__name__}") from exc
    rec = _wrap(raw, farm_id, lon, lat, now.isoformat(timespec="seconds"))
    LIVE_DIR.mkdir(parents=True, exist_ok=True)
    (LIVE_DIR / record_name(farm_id, now.date().isoformat())).write_text(
        json.dumps(rec, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return rec


def load_recording(farm_id: str, fetched: date) -> dict | None:
    """A recording fetched on `fetched`, from var/weather then fixtures/weather."""
    for folder in (LIVE_DIR, FIXTURE_DIR):
        p = folder / record_name(farm_id, fetched.isoformat())
        if p.is_file():
            return json.loads(p.read_text(encoding="utf-8"))
    return None


def _resting(farm_id: str) -> bool:
    """True while a recent live call for this farm failed: use the day before's recording instead."""
    failed_at = _last_failure.get(farm_id)
    return failed_at is not None and time.monotonic() - failed_at < RETRY_AFTER_SECONDS


def get_weather(farm_id: str, lon: float, lat: float, day: date, offline: bool | None = None,
                today: date | None = None) -> dict:
    """A wrapped Open-Meteo record that can serve `day`: fetched on `day`, else (offline, or the
    network failing) fetched the day before. At most one live call per farm and day. Raises
    WeatherUnavailable; never invents a value."""
    if offline is None:
        offline = os.environ.get("OFFLINE") == "1"
    rec = load_recording(farm_id, day)
    if rec is not None:
        return rec
    today = today or datetime.now(UAE).date()
    if not offline and day == today and not _resting(farm_id):
        try:
            return fetch_live(farm_id, lon, lat)
        except WeatherUnavailable:
            _last_failure[farm_id] = time.monotonic()
    rec = load_recording(farm_id, day - timedelta(days=1))
    if rec is not None:
        return rec
    raise WeatherUnavailable(f"no forecast for {farm_id} fetched on {day} or the day before"
                             + (" (OFFLINE=1)" if offline else ""))
