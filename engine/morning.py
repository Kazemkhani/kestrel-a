"""The morning-line calculator: minutes per line today, and the next flush day. Method: docs/METHOD.md#morning.

`advise(farm, weather, constants, day)` is a pure function: no network, no clock, no randomness.
- farm: a profile from engine/farms.py (format saqi-farm-profile-1)
- weather: a wrapped Open-Meteo record from engine/weather.py (raw response plus fetched_at)
- constants: engine/constants.json as loaded; every coefficient lives there with its source
- day: the date the line is for

It returns the morning structure (docs/CONTRACT.md section 2, data/morning/<farm>/<date>.json, with
added keys `lines`, `flush`, `working`, `refusal`, `sources`). Status is "advice" or "keep_usual".
There is no partial advice: any missing, stale or out-of-range input gives keep_usual with the reason.

Safety rule (03-PRODUCT-SAQI.md section 7), enforced here and in tests/engine/test_morning.py:
- every advised day delivers at least that day's crop need, at the weakest quarter of emitters;
- the flush week delivers at least seven days of crop need plus the week's leaching need;
- minutes are only ever rounded up.

The only numbers in this file are unit conversions (60 minutes in an hour; 1 mm over 1 square metre is
1 litre) and list positions. Every other number is read from the constants file.

Command line:
  python -m engine.morning --farm F-00 [--date 2026-12-10] [--lang ur] [--json] [--write]
  python -m engine.morning --check-constants
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONSTANTS_PATH = ROOT / "engine" / "constants.json"
VERSION = "morning-1"
MINUTES_PER_HOUR = 60
SECONDS_PER_MINUTE = 60
LITRES_PER_MM_M2 = 1.0  # 1 mm of water over 1 square metre is 1 litre
WEEK = 7  # days in a week
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
STANDIN_SOURCE = "STAND-IN: invented, not measured"


class ConstantsNotChecked(RuntimeError):
    """Raised when any constant has no recorded check at its source. Nothing is written."""


# ---------------------------------------------------------------- helpers


def load_constants(path: Path = CONSTANTS_PATH) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def check_constants(constants: dict) -> tuple[int, list[str]]:
    entries = constants.get("constants", {})
    missing = sorted(k for k, v in entries.items() if not v.get("checked_at_source"))
    return len(entries) - len(missing), missing


def require_checked(constants: dict) -> dict:
    checked, missing = check_constants(constants)
    if missing or not checked:
        raise ConstantsNotChecked(f"constants with no check at source: {', '.join(missing) or 'none listed'}")
    return constants["constants"]


def num(value, unit, kind, source, assumption=None, why_missing=None) -> dict:
    n = {"value": value, "unit": unit, "kind": kind, "source": source}
    if assumption is not None:
        n["assumption"] = assumption
    if value is None:
        n["why_missing"] = why_missing or "not available"
    return n


def ceil_to(x: float, step: float) -> int:
    """Round up to the next multiple of step; a value already on a multiple stays (40 stays 40, 41 becomes 45).
    The value is first rounded to 6 decimals so float noise (40.0000000001) does not add a step."""
    return int(math.ceil(round(x, 6) / step) * step)


def next_weekday(day: date, weekday: str) -> date:
    target = WEEKDAYS.index(weekday)
    return day + timedelta(days=(target - day.weekday()) % WEEK)


def day_name_en(d: date) -> str:
    return WEEKDAYS[d.weekday()].capitalize()


def cite(c: dict, key: str) -> str:
    e = c[key]
    where = e.get("url") or e.get("document")
    return f"{e['document']}, {e['locator']} ({where}; read {e['checked_at_source']})"


def short_cite(c: dict, key: str) -> str:
    e = c[key]
    return f"{e['document']}: {e['locator'].split(':')[0]}" + (f" ({e['url']})" if e.get("url") else "")


# ---------------------------------------------------------------- the farm's measured inputs


def _measured_source(farm: dict, what: str) -> str:
    return STANDIN_SOURCE if farm.get("stand_in") else what


def bucket_flows(line: dict) -> list[float]:
    """Litres per minute for each emitter caught on this line."""
    out = []
    for c in (line.get("bucket_test") or {}).get("catches") or []:
        litres, seconds = c.get("litres"), c.get("seconds")
        if isinstance(litres, (int, float)) and isinstance(seconds, (int, float)) and litres >= 0 and seconds > 0:
            out.append(litres / seconds * SECONDS_PER_MINUTE)
    return out


def latest_well_reading(farm: dict, day: date) -> dict | None:
    rs = [r for r in farm.get("well_readings") or [] if r.get("date") and date.fromisoformat(r["date"]) <= day]
    return max(rs, key=lambda r: r["date"]) if rs else None


# ---------------------------------------------------------------- the calculation


def advise(farm: dict, weather: dict | None, constants: dict, day: date) -> dict:
    c = require_checked(constants)
    refusals: list[dict] = []
    working: list[dict] = []

    def refuse(code: str, reason: str, expert: bool = False):
        refusals.append({"code": code, "reason": reason, "expert": expert})

    fixture = bool(farm.get("fixture"))
    stand_in = bool(farm.get("stand_in"))
    msrc = (lambda what: _measured_source(farm, what))
    weekday = farm.get("flush_weekday")
    round_step = c["round_up_to_minutes"]["value"]

    # --- 0. Method
    method = farm.get("irrigation_method")
    if method not in c["irrigation_methods_advised"]["value"]:
        refuse("method_not_advised", f"irrigation method {method!r}: Saqi version 1 advises drip and bubbler farms only")

    # --- 1. Weather: today's ET0, and the window's humidity and wind
    days: dict[str, dict] = {}
    fetched_on = None
    if weather is None:
        refuse("no_weather", "no weather forecast for the farm")
    else:
        from engine.weather import summarise  # pure function, no network

        days = summarise(weather.get("raw") or {})
        fetched_on = date.fromisoformat(str(weather.get("fetched_at", ""))[:10]) if weather.get("fetched_at") else None
        max_age = c["weather_max_age_days"]["value"]
        if fetched_on is None or not (day - timedelta(days=max_age) <= fetched_on <= day):
            refuse("weather_stale", f"the forecast was fetched on {fetched_on}, not on {day} or the day before")
    today_w = days.get(day.isoformat(), {})
    et0 = today_w.get("et0_mm")
    if weather is not None and et0 is None:
        refuse("no_et0_today", f"the forecast holds no reference evapotranspiration for {day}")
    elif et0 is not None and et0 < 0:
        refuse("et0_out_of_range", f"reference evapotranspiration {et0} mm is below zero")

    # --- 2. Crop factor, with FAO-56 equation 62 (adds water only)
    kc_tab = c["crop_factor_date_palm"]["value"]
    adj = c["crop_factor_climate_adjustment"]
    lim, k = adj["limits"], adj["coefficients"]
    wc = c["wind_height_conversion"]["coefficients"]
    window = [day + timedelta(days=i) for i in range(-WEEK, WEEK)]
    complete = [days[d.isoformat()] for d in window
                if d.isoformat() in days and days[d.isoformat()]["rhmin_pct"] is not None
                and days[d.isoformat()]["wind10_mean_ms"] is not None]
    kc = None
    if weather is not None:
        if len(complete) < c["climate_window_min_days"]["value"]:
            refuse("weather_incomplete", f"only {len(complete)} complete days of humidity and wind in the forecast window")
        else:
            to_u2 = wc["numerator"] / math.log(wc["a"] * wc["z_m"] - wc["b"])
            u2_raw = sum(x["wind10_mean_ms"] for x in complete) / len(complete) * to_u2
            rh_raw = sum(x["rhmin_pct"] for x in complete) / len(complete)
            h_farm = farm.get("palm_height_m")
            h_raw = h_farm if isinstance(h_farm, (int, float)) else c["date_palm_height_m"]["value"]
            u2 = min(max(u2_raw, lim["u2_min"]), lim["u2_max"])
            rh = min(max(rh_raw, lim["rhmin_min"]), lim["rhmin_max"])
            h = min(max(h_raw, lim["h_min"]), lim["h_max"])
            delta = (k["wind"] * (u2 - k["wind_ref"]) - k["humidity"] * (rh - k["humidity_ref"])) \
                * (h / k["height_ref"]) ** k["height_power"]
            kc = round(kc_tab + max(0.0, delta), 4)
            working.append({
                "step": "crop factor",
                "formula": "Kc = Kc mid (Tab) + max(0, [0.04 (u2 - 2) - 0.004 (RHmin - 45)] (h / 3) ^ 0.3); "
                           "u2 = u10 x 4.87 / ln(67.8 x 10 - 5.42)",
                "values": {"kc_mid_table": kc_tab, "u10_mean_ms": round(u2_raw / to_u2, 3), "u2_ms": round(u2_raw, 3),
                           "u2_used_ms": round(u2, 3), "rhmin_mean_pct": round(rh_raw, 2), "rhmin_used_pct": round(rh, 2),
                           "h_m": h, "h_from": "farm profile, measured" if isinstance(h_farm, (int, float))
                           else "FAO-56 Table 12, date palms", "adjustment": round(delta, 4),
                           "days_in_window": len(complete)},
                "result": kc,
                "sources": [short_cite(c, "crop_factor_date_palm"), short_cite(c, "crop_factor_climate_adjustment"),
                            short_cite(c, "wind_height_conversion")],
            })

    # --- 3. Area each palm draws from
    sp = farm.get("palm_spacing_m") or {}
    area = None
    if isinstance(sp.get("in_row"), (int, float)) and isinstance(sp.get("between_rows"), (int, float)) \
            and sp["in_row"] > 0 and sp["between_rows"] > 0:
        area = sp["in_row"] * sp["between_rows"]
    else:
        refuse("no_palm_spacing", "the palm spacing (in the row and between rows) has not been measured")

    # --- 4. Bucket test: flow per line and the weakest quarter (application efficiency)
    lines_in = farm.get("lines") or []
    if not lines_in:
        refuse("no_lines", "the farm profile lists no irrigation lines")
    bt_max_age = c["bucket_test_max_age_days"]["value"]
    all_flows: list[float] = []
    line_flow: dict[str, float] = {}
    for line in lines_in:
        lid = line.get("line_id")
        flows = bucket_flows(line)
        bt = line.get("bucket_test") or {}
        if len(flows) < c["min_bucket_emitters_per_line"]["value"]:
            refuse("bucket_test_missing", f"line {lid}: {len(flows)} emitters caught, at least "
                   f"{c['min_bucket_emitters_per_line']['value']} needed")
            continue
        bt_date = date.fromisoformat(bt["date"]) if bt.get("date") else None
        if bt_date is None or bt_date > day or (day - bt_date).days > bt_max_age:
            refuse("bucket_test_stale", f"line {lid}: bucket test dated {bt_date}, older than {bt_max_age} days or missing")
            continue
        for key in ("palms", "emitters_per_palm"):
            v = line.get(key)
            if not isinstance(v, (int, float)) or v <= 0:
                refuse("line_count_missing", f"line {lid}: {key} not counted")
        all_flows.extend(flows)
        line_flow[lid] = sum(flows) / len(flows)
    eu = None
    if len(all_flows) >= c["min_bucket_emitters"]["value"] and not any(r["code"].startswith("bucket") for r in refusals):
        s = sorted(all_flows)
        n_low = math.ceil(len(s) / 4)
        eu = round((sum(s[:n_low]) / n_low) / (sum(s) / len(s)), 4)
        working.append({
            "step": "application efficiency",
            "formula": "mean flow of the lowest quarter of emitters caught / mean flow of all emitters caught",
            "values": {"emitters": len(s), "lowest_quarter": n_low, "flows_l_per_min": [round(x, 4) for x in s]},
            "result": eu,
            "sources": [short_cite(c, "application_efficiency_default"), short_cite(c, "min_bucket_emitters")],
        })
    elif lines_in and not any(r["code"].startswith("bucket") for r in refusals):
        refuse("bucket_test_missing", f"{len(all_flows)} emitters caught on the farm, at least "
               f"{c['min_bucket_emitters']['value']} needed")

    # --- 5. Well reading and the leaching requirement (FAO-29 equations 9 and 7)
    ece = c["soil_ec_threshold_date_palm"]["value"]
    ecw_max = c["soil_ec_table_max_date_palm"]["value"]
    mult = c["leaching_equation"]["coefficients"]["ece_multiplier"]
    reading = latest_well_reading(farm, day)
    ecw = lr = None
    if reading is None:
        refuse("no_well_reading", "no well reading on or before this day")
    else:
        age = (day - date.fromisoformat(reading["date"])).days
        ecw = reading.get("ec_ds_per_m")
        if reading.get("above_pen_range"):
            refuse("above_pen_range", "the well reading was above the pen's range", expert=True)
        elif not reading.get("pen_calibrated"):
            refuse("pen_not_calibrated", "the well reading was not taken with a calibrated pen")
        elif age > c["well_reading_max_age_days"]["value"]:
            refuse("well_reading_stale", f"the well reading is {age} days old; the limit is "
                   f"{c['well_reading_max_age_days']['value']} days")
        elif not isinstance(ecw, (int, float)) or ecw < 0:
            refuse("no_well_reading", "the well reading has no value")
        elif ecw > ecw_max:
            refuse("above_table_max", f"the well reads {ecw} dS/m, above the {ecw_max} dS/m that FAO Paper 29 "
                   "Table 4 covers for date palm", expert=True)
        else:
            denom = mult * ece - ecw
            lr_raw = ecw / denom if denom > 0 else None
            if lr_raw is None or lr_raw >= 1:
                refuse("leaching_impossible", f"at {ecw} dS/m, FAO Paper 29 equation (9) gives no leaching "
                       "fraction below 1, so no schedule can keep the soil within date palm tolerance", expert=True)
            else:
                lr = round(lr_raw, 4)
                working.append({
                    "step": "leaching requirement",
                    "formula": "LR = ECw / (5 x ECe - ECw)",
                    "values": {"ecw_ds_per_m": ecw, "ece_ds_per_m": ece, "reading_date": reading["date"],
                               "reading_age_days": age},
                    "result": lr,
                    "sources": [short_cite(c, "leaching_equation"), short_cite(c, "soil_ec_threshold_date_palm")],
                })

    # --- 6. Flush day
    if weekday not in WEEKDAYS:
        refuse("no_flush_day", "the farm has no agreed flush day")
        flush_day = None
    else:
        flush_day = next_weekday(day, weekday)
    flush_window = [flush_day - timedelta(days=i) for i in range(WEEK - 1, -1, -1)] if flush_day else []
    if weather is not None and flush_day is not None:
        gaps = [d.isoformat() for d in flush_window if days.get(d.isoformat(), {}).get("et0_mm") is None]
        if gaps:
            refuse("weather_incomplete", f"no reference evapotranspiration for the flush week days {', '.join(gaps)}")

    # --- 7. Daily needs, per palm
    ok = not refusals and None not in (et0, kc, area, eu, lr)

    def need(d: date) -> dict:
        e = days[d.isoformat()]["et0_mm"]
        crop_mm = kc * e
        net = crop_mm * area * LITRES_PER_MM_M2
        aw = net / (1 - lr)
        return {"et0_mm": e, "crop_need_mm": crop_mm, "net_l": net, "crop_gross_l": net / eu,
                "leach_l": aw - net, "leach_gross_l": (aw - net) / eu}

    lines_out: list[dict] = []
    line_slots_lines: list[dict] = []
    safety_checks: list[dict] = []
    today_need = week = None
    if ok:
        today_need = need(day)
        week = [need(d) for d in flush_window]
        flush_volume = sum(w["leach_gross_l"] for w in week)
        week_floor = sum(w["crop_gross_l"] for w in week) + flush_volume
        working.append({
            "step": "crop need today",
            "formula": "crop need (mm) = Kc x ET0; litres per palm = crop need x area per palm (1 mm over 1 m2 = 1 litre)",
            "values": {"et0_mm": et0, "kc": kc, "area_per_palm_m2": area},
            "result": round(today_need["net_l"], 2),
            "sources": [short_cite(c, "et0_variable"), short_cite(c, "crop_factor_date_palm")],
        })
        working.append({
            "step": "gross need today",
            "formula": "gross litres per palm = crop need litres / application efficiency",
            "values": {"net_l_per_palm": round(today_need["net_l"], 2), "application_efficiency": eu},
            "result": round(today_need["crop_gross_l"], 2),
            "sources": [short_cite(c, "application_efficiency_default")],
        })
        working.append({
            "step": "flush volume",
            "formula": "for each day of the flush week: leaching litres = crop need / (1 - LR) - crop need; "
                       "flush litres per palm = sum over the 7 days / application efficiency",
            "values": {"flush_week": [d.isoformat() for d in flush_window],
                       "et0_mm": [w["et0_mm"] for w in week], "lr": lr, "application_efficiency": eu},
            "result": round(flush_volume, 2),
            "sources": [short_cite(c, "applied_water_equation"), short_cite(c, "leaching_delivery")],
        })
        for i, line in enumerate(lines_in, start=1):
            lid = line["line_id"]
            per_palm = line_flow[lid] * line["emitters_per_palm"]  # litres per palm per minute
            run = ceil_to(today_need["crop_gross_l"] / per_palm, round_step)
            flush = ceil_to(flush_volume / per_palm, round_step)
            week_runs = [ceil_to(w["crop_gross_l"] / per_palm, round_step) for w in week]
            week_total = (sum(week_runs) + flush) * per_palm
            today_total = (run + (flush if flush_day == day else 0)) * per_palm
            today_floor = today_need["crop_gross_l"] + (flush_volume if flush_day == day else 0)
            checks = [
                {"rule": "today's run delivers at least today's gross crop need", "line": lid,
                 "delivered_l_per_palm": round(today_total, 3), "floor_l_per_palm": round(today_floor, 3),
                 "passed": today_total + 1e-6 >= today_floor},
                {"rule": "the flush week's runs and flush deliver at least 7 days of gross crop need plus the flush",
                 "line": lid, "delivered_l_per_palm": round(week_total, 3), "floor_l_per_palm": round(week_floor, 3),
                 "passed": week_total + 1e-6 >= week_floor},
            ]
            safety_checks.extend(checks)
            cur = line.get("current_run_minutes")
            how = line.get("current_run_how")
            cur_src = (STANDIN_SOURCE if stand_in else
                       ("timed by a teammate" if how == "timed" else "reported by the farm worker, not timed"))
            per_palm_h = per_palm * MINUTES_PER_HOUR
            lines_out.append({
                "line_id": lid,
                "n": i,
                "palms": num(line["palms"], "palms", "measured", msrc("counted by a teammate")),
                "flow_per_palm_l_per_min": num(round(per_palm, 4), "litres per palm per minute", "measured",
                                               msrc(f"bucket test on {line['bucket_test']['date']}, "
                                                    f"{len(bucket_flows(line))} emitters caught, times emitters per palm")),
                "flow_per_palm_l_per_h": num(round(per_palm_h, 2), "litres per palm per hour", "measured",
                                             msrc(f"bucket test on {line['bucket_test']['date']}")),
                "run_minutes": num(run, "minutes", "simulated", f"Saqi calculator {VERSION} for {day}",
                                   "gross crop need per palm divided by this line's measured flow per palm, rounded up "
                                   "to the next 5 minutes"),
                "current_run_minutes": (num(cur, "minutes", "measured", cur_src) if isinstance(cur, (int, float))
                                        else num(None, "minutes", "measured", "farm profile",
                                                 why_missing="the current run time was not recorded")),
                "flush_minutes": num(flush, "minutes", "simulated", f"Saqi calculator {VERSION}, flush week ending {flush_day}",
                                     "the week's leaching water per palm divided by this line's measured flow per palm, "
                                     "rounded up to the next 5 minutes"),
                "week_total_l_per_palm": num(round(week_total, 1), "litres per palm per week", "simulated",
                                             f"Saqi calculator {VERSION}", "advised minutes for the flush week, plus the "
                                             "flush, times this line's measured flow per palm"),
            })
            line_slots_lines.append({"n": i, "line_id": lid, "run_minutes": run, "flush_minutes": flush,
                                     "current_run_minutes": cur if isinstance(cur, (int, float)) else None})
        if not all(ch["passed"] for ch in safety_checks):
            refuse("safety_floor_failed", "an advised run fell below the crop need plus leaching floor")
            ok = False

    status = "advice" if ok and not refusals else "keep_usual"
    expert = any(r["expert"] for r in refusals)
    first = refusals[0] if refusals else None

    # --- contract inputs and outputs
    flows_l_h = [x["flow_per_palm_l_per_h"]["value"] for x in lines_out]
    uniform = lambda key: (len({x[key]["value"] for x in lines_out}) == 1) if lines_out else False  # noqa: E731
    by_line = "differs by line; each line's own value is under lines"
    why = (first["reason"] if first else None)
    inputs = {
        "et0_mm": num(et0, "millimetres per day", "simulated",
                      f"Open-Meteo forecast API, daily et0_fao_evapotranspiration for {day}, fetched {weather.get('fetched_at')}"
                      if weather else "Open-Meteo forecast API",
                      "model forecast for the weather grid cell, not a measurement on the farm", why_missing=why),
        "crop_factor": num(kc, "no unit", "simulated", short_cite(c, "crop_factor_date_palm"),
                           "Kc mid for date palms from FAO-56 Table 12, raised by equation 62 for this week's wind and "
                           "humidity when that adds water", why_missing=why),
        "crop_need_mm": num(round(today_need["crop_need_mm"], 3) if today_need else None, "millimetres per day",
                            "simulated", f"Saqi calculator {VERSION}", "crop factor times reference evapotranspiration",
                            why_missing=why),
        "area_per_palm_m2": num(area, "square metres per palm", "measured",
                                msrc(sp.get("how") or "palm spacing measured by a teammate"),
                                why_missing="the palm spacing has not been measured"),
        "application_efficiency": num(eu, "fraction", "simulated", "the farm's bucket test",
                                      "mean flow of the lowest quarter of emitters divided by the mean of all, so the "
                                      "weakest emitters still give the crop need", why_missing=why),
        "water_ec_ds_per_m": num(ecw if isinstance(ecw, (int, float)) else None, "dS/m", "measured",
                                 msrc(f"{reading.get('by_role', 'a teammate')}, calibrated pen, {reading['date']}")
                                 if reading else "farm profile", why_missing="no usable well reading"),
        "soil_ec_threshold_ds_per_m": num(ece, "dS/m", "simulated", short_cite(c, "soil_ec_threshold_date_palm"),
                                          "the soil salinity at which date palm keeps 100% yield potential, FAO Paper 29 Table 4"),
        "leaching_fraction": num(lr, "fraction", "simulated", short_cite(c, "leaching_equation"),
                                 "FAO Paper 29 equation (9) with the well reading and the date palm threshold",
                                 why_missing=why),
        "flow_per_palm_l_per_h": (num(flows_l_h[0], "litres per palm per hour", "measured", msrc("bucket test"))
                                  if lines_out and uniform("flow_per_palm_l_per_h")
                                  else num(None, "litres per palm per hour", "measured", "bucket test",
                                           why_missing=by_line if lines_out else (why or "no bucket test"))),
    }
    calc_src = f"Saqi calculator {VERSION} for {day}"

    def farm_level(key, unit, assumption):
        if lines_out and uniform(key):
            v = dict(lines_out[0][key])
            return v
        return num(None, unit, "simulated", calc_src, assumption, why_missing=by_line if lines_out else why)

    def longest_line(key, unit, what):
        """The farm's minutes are the longest line's: the watering is done only when that line is done. Each line's
        own minutes stay under lines, and the voice line and the card read those."""
        if not lines_out:
            return num(None, unit, "simulated", calc_src, what, why_missing=why)
        top = max(lines_out, key=lambda x: x[key]["value"])
        v = num(top[key]["value"], unit, "simulated", calc_src,
                f"the longest line's {what} ({top['line_id']}); each line's own minutes are under lines")
        v["line_id"] = top["line_id"]
        return v

    outputs = {
        "net_l_per_palm": num(round(today_need["net_l"], 1) if today_need else None, "litres per palm per day",
                              "simulated", calc_src, "crop need in millimetres times the area each palm draws from",
                              why_missing=why),
        "gross_l_per_palm": num(round(today_need["crop_gross_l"], 1) if today_need else None, "litres per palm per day",
                                "simulated", calc_src, "crop need per palm divided by the bucket test's efficiency",
                                why_missing=why),
        "run_minutes": longest_line("run_minutes", "minutes", "run: gross need divided by flow per palm, rounded up"),
        "current_run_minutes": farm_level("current_run_minutes", "minutes", "as recorded for each line"),
        "flush_day": flush_day.isoformat() if (flush_day and status == "advice") else None,
        "flush_minutes": longest_line("flush_minutes", "minutes",
                                      "flush: the week's leaching water divided by flow per palm"),
        "week_total_l_per_palm": farm_level("week_total_l_per_palm", "litres per palm per week",
                                            "advised minutes times flow per palm"),
        "week_floor_l_per_palm": num(round(week_floor, 1) if week else None, "litres per palm per week", "simulated",
                                     calc_src, "seven days of gross crop need plus the week's flush water",
                                     why_missing=why),
    }
    if status != "advice":
        lines_out, line_slots_lines = [], []
        for key in ("run_minutes", "flush_minutes", "week_total_l_per_palm"):
            outputs[key] = num(None, outputs[key]["unit"], "simulated", calc_src, "no advice today",
                               why_missing=why or "no advice today")

    reason = first["reason"] if first else "every input present, fresh and in range; the floor holds on every line"
    return {
        "fixture": fixture,
        "stand_in": stand_in,
        "farm_code": farm.get("farm_id"),
        "date": day.isoformat(),
        "calculator_version": VERSION,
        "status": status,
        "refusal": ({"code": first["code"], "reason": first["reason"], "expert_needed": expert,
                     "all": refusals} if refusals else None),
        "inputs": inputs,
        "outputs": outputs,
        "lines": lines_out,
        "flush": ({"day": flush_day.isoformat(), "day_name_en": day_name_en(flush_day), "is_today": flush_day == day,
                   "week": [d.isoformat() for d in flush_window], "delivery": c["leaching_delivery"]["value"]}
                  if (flush_day and status == "advice") else None),
        "working": working,
        "weather": ({"fetched_at": weather.get("fetched_at"), "point_sent": weather.get("point_sent"),
                     "grid_point_used": weather.get("grid_point_used"),
                     "credit_line": weather.get("credit_line", "Weather data by Open-Meteo.com (CC BY 4.0)")}
                    if weather else None),
        "safety": {
            "passed": status == "advice",
            "rule": "Saqi never advises less than the crop need plus the leaching need; any missing, stale or "
                    "out-of-range input means keep your usual schedule (03-PRODUCT-SAQI.md section 7)",
            "reason": reason,
            "checks": safety_checks,
        },
        "line_slots": {
            "status": status,
            "kind": "advice" if status == "advice" else ("expert_needed" if expert else "keep_usual"),
            "date": day.isoformat(),
            "weekday": WEEKDAYS[day.weekday()],
            "day_name_en": day_name_en(day),
            "flush_weekday": weekday if status == "advice" else None,
            "flush_day_name_en": day_name_en(flush_day) if (flush_day and status == "advice") else None,
            "flush_is_today": bool(flush_day == day) if status == "advice" else False,
            "lines": line_slots_lines,
        },
        "sources": [{"id": key, "value": c[key]["value"], "document": c[key]["document"], "locator": c[key]["locator"],
                     "url": c[key].get("url"), "checked_at_source": c[key]["checked_at_source"]}
                    for key in ("et0_variable", "crop_factor_date_palm", "crop_factor_climate_adjustment",
                                "wind_height_conversion", "application_efficiency_default", "soil_ec_threshold_date_palm",
                                "leaching_equation", "applied_water_equation", "leaching_delivery")],
    }


def week_view(farm: dict, weather: dict, constants: dict, day: date) -> dict:
    """The flush week as the farm card shows it: litres per palm needed, given now, and advised.

    needed = the palms' crop need plus the leaching need, at the palm (before losses);
    given now = each line's measured flow times the run minutes recorded for it, times 7 days;
    advised = what the morning lines of the flush week deliver.
    """
    m = advise(farm, weather, constants, day)
    if m["status"] != "advice":
        return {"status": m["status"], "refusal": m["refusal"], "morning": m}
    from engine.weather import summarise

    c = constants["constants"]
    days = summarise(weather["raw"])
    kc = m["inputs"]["crop_factor"]["value"]
    area = m["inputs"]["area_per_palm_m2"]["value"]
    lr = m["inputs"]["leaching_fraction"]["value"]
    week_days = m["flush"]["week"]
    crop = sum(kc * days[d]["et0_mm"] * area * LITRES_PER_MM_M2 for d in week_days)
    leach = sum(kc * days[d]["et0_mm"] * area * LITRES_PER_MM_M2 * (1 / (1 - lr) - 1) for d in week_days)
    palms = sum(x["palms"]["value"] for x in m["lines"])
    given = None
    if all(isinstance(x["current_run_minutes"]["value"], (int, float)) for x in m["lines"]):
        given = sum(x["palms"]["value"] * x["current_run_minutes"]["value"] * x["flow_per_palm_l_per_min"]["value"]
                    for x in m["lines"]) / palms * WEEK
    advised = sum(x["palms"]["value"] * x["week_total_l_per_palm"]["value"] for x in m["lines"]) / palms
    src = f"Saqi calculator {VERSION}, flush week {week_days[0]} to {week_days[-1]}"
    return {
        "status": "advice",
        "week": week_days,
        "needed_crop_l_per_palm": num(round(crop), "litres per palm per week", "simulated", src,
                                      "crop factor times the forecast reference evapotranspiration times the area each palm draws from"),
        "needed_flush_l_per_palm": num(round(leach), "litres per palm per week", "simulated", src,
                                       "FAO Paper 29 leaching water for the week's crop need and the latest well reading"),
        "given_now_l_per_palm": (num(round(given), "litres per palm per week", "simulated", src,
                                     "measured emitter flow times the run minutes recorded for each line, every day; "
                                     "flow measured by bucket test, minutes as recorded")
                                 if given is not None else
                                 num(None, "litres per palm per week", "simulated", src, "as recorded",
                                     why_missing="a line's current run time was not recorded")),
        "advised_l_per_palm": num(round(advised), "litres per palm per week", "simulated", src,
                                  "the morning lines' minutes for the flush week, plus the flush, times measured flow"),
        "morning": m,
        "constants_used": [short_cite(c, k) for k in ("crop_factor_date_palm", "leaching_equation")],
    }


# ---------------------------------------------------------------- command line


def _today_uae() -> date:
    from engine.weather import UAE
    return datetime.now(UAE).date()


def run_for(farm_id: str, day: date | None = None, offline: bool | None = None) -> tuple[dict, dict, dict | None]:
    """Load the farm, the constants and the weather, then advise. Returns (morning, farm, weather)."""
    from engine.farms import load_farm
    from engine.weather import WeatherUnavailable, get_weather

    farm = load_farm(farm_id)
    constants = load_constants()
    day = day or _today_uae()
    loc = farm.get("location") or {}
    weather, note = None, None
    if isinstance(loc.get("lon"), (int, float)) and isinstance(loc.get("lat"), (int, float)):
        try:
            weather = get_weather(farm_id, loc["lon"], loc["lat"], day, offline=offline)
        except WeatherUnavailable as exc:
            note = str(exc)
    else:
        note = "the farm profile has no location"
    m = advise(farm, weather, constants, day)
    if note and m["refusal"]:
        for r in m["refusal"]["all"]:
            if r["code"] == "no_weather":
                r["reason"] = f"no weather forecast: {note}"
        m["refusal"]["reason"] = m["refusal"]["all"][0]["reason"]
        m["safety"]["reason"] = m["refusal"]["reason"]
    return m, farm, weather


def summary_line(m: dict) -> str:
    if m["status"] == "advice":
        run = ",".join(f"{x['line_id']}:{x['run_minutes']['value']}" for x in m["lines"])
        fl = ",".join(f"{x['line_id']}:{x['flush_minutes']['value']}" for x in m["lines"])
        return (f"MORNING {m['farm_code']} {m['date']} status=advice run={run} "
                f"flush={m['flush']['day_name_en'].lower()}:{fl}")
    return f"MORNING {m['farm_code']} {m['date']} status=keep_usual run=none flush=none ({m['refusal']['code']})"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m engine.morning")
    ap.add_argument("--farm")
    ap.add_argument("--date")
    ap.add_argument("--lang", default=None, choices=["ur", "hi", "bn", "ml", "ar", "en"])
    ap.add_argument("--json", action="store_true", help="print the full morning structure")
    ap.add_argument("--write", action="store_true",
                    help="write data/morning/<farm>/<date>.json (stand-in) or private/morning/ (real farm)")
    ap.add_argument("--check-constants", action="store_true")
    a = ap.parse_args(argv)
    if a.check_constants:
        k, missing = check_constants(load_constants())
        for name in missing:
            print(f"not checked: {name}")
        print(f"CONSTANTS: {k} checked at source, {len(missing)} null")
        return 0 if not missing else 1
    if not a.farm:
        ap.error("--farm is required")
    day = date.fromisoformat(a.date) if a.date else None
    m, farm, _ = run_for(a.farm, day)
    if a.lang:
        from voice.lines import render
        m["spoken"] = render(m["line_slots"], a.lang)
    if a.json:
        print(json.dumps(m, indent=2, ensure_ascii=False))
    else:
        for step in m["working"]:
            print(f"  {step['step']}: {step['result']}  [{step['formula']}]")
        if m["status"] != "advice":
            print(f"  refused: {m['refusal']['reason']}")
        if a.lang:
            print(f"  {a.lang}: {m['spoken']['text']}")
    if a.write:
        folder = (ROOT / "data" / "morning" if farm.get("stand_in") else ROOT / "private" / "morning") / m["farm_code"]
        folder.mkdir(parents=True, exist_ok=True)
        out = {k: v for k, v in m.items() if k != "spoken"}
        (folder / f"{m['date']}.json").write_text(json.dumps(out, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                                                  encoding="utf-8")
    print(summary_line(m))
    return 0


if __name__ == "__main__":
    sys.exit(main())
