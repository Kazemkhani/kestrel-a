"""The morning-line calculator: hand-worked answers, the safety floor, refusals. No network.

Constants here are INVENTED round numbers (tests/engine/constants_fixture.json) so every answer can be
worked by hand; docs/MORNING-EXAMPLES.md works the same cases step by step. One test reads the real
constants file to check that every entry names its source and was checked.
"""

from __future__ import annotations

import copy
import json
import socket
from datetime import date, timedelta
from pathlib import Path

import pytest

from engine import morning
from engine.morning import ConstantsNotChecked, advise, ceil_to, week_view

HERE = Path(__file__).resolve().parent
FIXTURE = json.loads((HERE / "constants_fixture.json").read_text(encoding="utf-8"))
REAL = morning.load_constants()
DAY = date(2026, 12, 10)  # a Thursday


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("a test tried to open a network connection")
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)


def weather(day=DAY, et0=5.0, rh=45, wind10=1.0, fetched=None, et0_by_day=None, drop=()):
    """A wrapped Open-Meteo record: daily ET0 and 24 hourly humidity and wind values per day."""
    days = [day + timedelta(days=i) for i in range(-7, 8)]
    times, values, h_time, h_rh, h_ws = [], [], [], [], []
    for d in days:
        if d.isoformat() in drop:
            continue
        times.append(d.isoformat())
        values.append((et0_by_day or {}).get(d.isoformat(), et0))
        for h in range(24):
            h_time.append(f"{d.isoformat()}T{h:02d}:00")
            h_rh.append(rh)
            h_ws.append(wind10)
    raw = {"daily": {"time": times, "et0_fao_evapotranspiration": values},
           "hourly": {"time": h_time, "relative_humidity_2m": h_rh, "wind_speed_10m": h_ws}}
    return {"fetched_at": f"{(fetched or day).isoformat()}T06:00:00+04:00", "point_sent": [53.73, 23.09], "raw": raw}


def farm(**over):
    f = {
        "format": "saqi-farm-profile-1", "farm_id": "F-99", "stand_in": True, "fixture": True,
        "label": "STAND-IN test farm", "irrigation_method": "drip",
        "palm_spacing_m": {"in_row": 10, "between_rows": 10, "how": "test"},
        "palm_height_m": None, "flush_weekday": "friday",
        "lines": [
            {"line_id": "L1", "palms": 20, "emitters_per_palm": 5, "current_run_minutes": 90,
             "current_run_how": "reported",
             "bucket_test": {"date": "2026-12-09", "catches": [{"litres": 1.0, "seconds": 60}] * 3}},
            {"line_id": "L2", "palms": 20, "emitters_per_palm": 5, "current_run_minutes": 90,
             "current_run_how": "timed",
             "bucket_test": {"date": "2026-12-09", "catches": [{"litres": 2.0, "seconds": 120}] * 3}},
        ],
        "well_readings": [{"date": "2026-12-09", "ec_ds_per_m": 5.0, "pen_calibrated": True,
                           "above_pen_range": False}],
    }
    f.update(over)
    return f


def run(f=None, w="default", c=FIXTURE, day=DAY):
    return advise(f or farm(), weather() if w == "default" else w, c, day)


# ------------------------------------------------------------------ hand-worked example A


def test_hand_worked_example_a():
    """docs/MORNING-EXAMPLES.md example A: ET0 5 mm, Kc 1.0, 100 m2, flow 5 l/min/palm, ECw 5, ECe 5."""
    m = run()
    assert m["status"] == "advice", m["refusal"]
    assert m["inputs"]["crop_factor"]["value"] == 1.0
    assert m["inputs"]["crop_need_mm"]["value"] == 5.0
    assert m["outputs"]["net_l_per_palm"]["value"] == 500.0
    assert m["inputs"]["application_efficiency"]["value"] == 1.0
    assert m["outputs"]["gross_l_per_palm"]["value"] == 500.0
    assert m["inputs"]["leaching_fraction"]["value"] == 0.25
    assert [x["run_minutes"]["value"] for x in m["lines"]] == [100, 100]
    # leaching per day 500 / 0.75 - 500 = 166.67 l; 7 days = 1166.67 l; / 5 l/min = 233.3 min -> 235
    assert [x["flush_minutes"]["value"] for x in m["lines"]] == [235, 235]
    assert m["flush"]["day"] == "2026-12-11" and m["flush"]["is_today"] is False
    assert m["outputs"]["week_floor_l_per_palm"]["value"] == round(7 * 500 + 7 * 500 / 3, 1)


def test_unit_check_one_mm_over_one_square_metre_is_one_litre():
    w = weather(et0=1.0)
    f = farm(palm_spacing_m={"in_row": 1, "between_rows": 1})
    m = advise(f, w, FIXTURE, DAY)
    assert m["outputs"]["net_l_per_palm"]["value"] == 1.0


def test_minutes_round_up_to_the_next_five():
    assert ceil_to(40, 5) == 40
    assert ceil_to(40.0000000001, 5) == 40
    assert ceil_to(41, 5) == 45
    assert ceil_to(0.2, 5) == 5
    # 410 litres gross / 10 l/min per palm = 41 minutes -> 45
    m = run(w=weather(et0=4.1), f=farm(lines=[dict(farm()["lines"][0], emitters_per_palm=10)] + farm()["lines"][1:]))
    assert m["lines"][0]["run_minutes"]["value"] == 45


def test_application_efficiency_from_the_weakest_quarter():
    lines = copy.deepcopy(farm()["lines"])
    lines[0]["bucket_test"]["catches"] = [{"litres": 0.8, "seconds": 60}, {"litres": 1.0, "seconds": 60},
                                          {"litres": 1.2, "seconds": 60}]
    m = run(f=farm(lines=lines))
    # flows 0.8, 1.0, 1.0, 1.0, 1.0, 1.2: lowest quarter is ceil(6/4) = 2 emitters, mean 0.9; all mean 1.0
    assert m["inputs"]["application_efficiency"]["value"] == 0.9
    # gross 500 / 0.9 = 555.6 l; line 1 flow 1.0 x 5 = 5 l/min -> 111.1 -> 115
    assert m["lines"][0]["run_minutes"]["value"] == 115


# ------------------------------------------------------------------ the safety floor


@pytest.mark.parametrize("et0,ecw,flows", [
    (5.0, 5.0, (1.0, 2.0)), (7.3, 1.2, (0.37, 0.91)), (2.1, 9.9, (0.5, 0.5)), (11.4, 3.3, (1.7, 0.23)),
    (0.4, 0.0, (2.0, 2.0)),
])
def test_never_below_crop_need_plus_leaching(et0, ecw, flows):
    lines = copy.deepcopy(farm()["lines"])
    for line, q in zip(lines, flows):
        line["bucket_test"]["catches"] = [{"litres": q, "seconds": 60}, {"litres": q * 0.9, "seconds": 60},
                                          {"litres": q * 1.05, "seconds": 60}]
    f = farm(lines=lines, well_readings=[dict(farm()["well_readings"][0], ec_ds_per_m=ecw)])
    w = weather(et0=et0, et0_by_day={(DAY + timedelta(days=1)).isoformat(): et0 * 1.3})
    m = advise(f, w, FIXTURE, DAY)
    assert m["status"] == "advice", m["refusal"]
    gross = m["outputs"]["gross_l_per_palm"]["value"]
    floor = m["outputs"]["week_floor_l_per_palm"]["value"]
    for x in m["lines"]:
        per_min = x["flow_per_palm_l_per_min"]["value"]
        assert x["run_minutes"]["value"] * per_min >= gross - 0.1
        assert x["week_total_l_per_palm"]["value"] >= floor - 0.1
    assert m["safety"]["passed"] and all(ch["passed"] for ch in m["safety"]["checks"])


def test_flush_day_today_delivers_the_flush_too():
    friday = date(2026, 12, 11)
    m = advise(farm(), weather(day=friday), FIXTURE, friday)
    assert m["flush"]["is_today"] is True and m["line_slots"]["flush_is_today"] is True
    today_checks = [ch for ch in m["safety"]["checks"] if ch["rule"].startswith("today")]
    assert all(ch["floor_l_per_palm"] > 500 for ch in today_checks)


def test_advice_can_go_up():
    lines = copy.deepcopy(farm()["lines"])
    for line in lines:
        line["current_run_minutes"] = 30
    m = run(f=farm(lines=lines), w=weather(et0=9.0))
    assert all(x["run_minutes"]["value"] > 30 for x in m["lines"])


def test_climate_adjustment_only_adds_water():
    dry_windy = run(w=weather(rh=10, wind10=10.0))
    humid_calm = run(w=weather(rh=80, wind10=0.5))
    assert dry_windy["inputs"]["crop_factor"]["value"] > 1.0
    assert humid_calm["inputs"]["crop_factor"]["value"] == 1.0
    # u2 limited to 6 and RHmin to 20: 1.0 + [0.04 x 4 - 0.004 x (20 - 45)] x (3/3)^0.3 = 1.26
    assert dry_windy["inputs"]["crop_factor"]["value"] == 1.26


# ------------------------------------------------------------------ refusals: keep your usual schedule


def _bad(**over):
    return farm(**over)


REFUSALS = {
    "no weather": (farm(), None, "no_weather", False),
    "ET0 for another day only": (farm(), weather(drop=(DAY.isoformat(),)), "no_et0_today", False),
    "stale forecast": (farm(), weather(fetched=DAY - timedelta(days=3)), "weather_stale", False),
    "no bucket test": (farm(lines=[{k: v for k, v in ln.items() if k != "bucket_test"} for ln in farm()["lines"]]),
                       "default", "bucket_test_missing", False),
    "too few emitters": (farm(lines=[dict(ln, bucket_test={"date": "2026-12-09", "catches": ln["bucket_test"]["catches"][:2]})
                                     for ln in farm()["lines"]]), "default", "bucket_test_missing", False),
    "old bucket test": (farm(lines=[dict(ln, bucket_test=dict(ln["bucket_test"], date="2026-08-01"))
                                    for ln in farm()["lines"]]), "default", "bucket_test_stale", False),
    "well reading 31 days old": (farm(well_readings=[dict(farm()["well_readings"][0], date="2026-11-09")]),
                                 "default", "well_reading_stale", False),
    "pen not calibrated": (farm(well_readings=[dict(farm()["well_readings"][0], pen_calibrated=False)]),
                           "default", "pen_not_calibrated", False),
    "above pen range": (farm(well_readings=[dict(farm()["well_readings"][0], above_pen_range=True, ec_ds_per_m=None)]),
                        "default", "above_pen_range", True),
    "above the FAO table": (farm(well_readings=[dict(farm()["well_readings"][0], ec_ds_per_m=20.5)]),
                            "default", "above_table_max", True),
    "leaching impossible": (farm(well_readings=[dict(farm()["well_readings"][0], ec_ds_per_m=12.5)]),
                            "default", "leaching_impossible", True),
    "no well reading": (farm(well_readings=[]), "default", "no_well_reading", False),
    "flood irrigation": (farm(irrigation_method="flood"), "default", "method_not_advised", False),
    "no palm spacing": (farm(palm_spacing_m=None), "default", "no_palm_spacing", False),
    "no flush day": (farm(flush_weekday=None), "default", "no_flush_day", False),
    "palms not counted": (farm(lines=[dict(ln, palms=None) for ln in farm()["lines"]]), "default",
                          "line_count_missing", False),
    "flush week has a gap": (farm(), weather(drop=((DAY + timedelta(days=1)).isoformat(),)), "weather_incomplete", False),
}


@pytest.mark.parametrize("name", sorted(REFUSALS))
def test_any_missing_or_stale_input_means_keep_usual(name):
    f, w, code, expert = REFUSALS[name]
    m = run(f=f, w=w)
    assert m["status"] == "keep_usual"
    assert code in [r["code"] for r in m["refusal"]["all"]]
    assert m["refusal"]["expert_needed"] is expert
    assert m["line_slots"]["kind"] == ("expert_needed" if expert else "keep_usual")
    assert m["lines"] == [] and m["line_slots"]["lines"] == []
    for key in ("run_minutes", "flush_minutes"):
        assert m["outputs"][key]["value"] is None and m["outputs"][key]["why_missing"]
    assert m["outputs"]["flush_day"] is None and m["flush"] is None


def test_unchecked_constant_raises_and_writes_nothing(tmp_path):
    bad = copy.deepcopy(REAL)
    bad["constants"]["crop_factor_date_palm"]["checked_at_source"] = None
    with pytest.raises(ConstantsNotChecked):
        advise(farm(), weather(), bad, DAY)


# ------------------------------------------------------------------ the shape of the answer


def _number_objects(obj):
    if isinstance(obj, dict):
        if "value" in obj and "unit" in obj:
            yield obj
        for v in obj.values():
            yield from _number_objects(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _number_objects(v)


def test_every_number_is_a_labelled_number_object():
    for m in (run(), run(w=None)):
        objs = list(_number_objects({"inputs": m["inputs"], "outputs": m["outputs"], "lines": m["lines"]}))
        assert objs
        for n in objs:
            assert n["kind"] in ("measured", "simulated") and n["source"]
            if n["kind"] == "simulated":
                assert n.get("assumption")
            if n["value"] is None:
                assert n.get("why_missing")


def test_line_slots_equal_the_outputs():
    m = run()
    for slot, line in zip(m["line_slots"]["lines"], m["lines"]):
        assert slot["run_minutes"] == line["run_minutes"]["value"]
        assert slot["flush_minutes"] == line["flush_minutes"]["value"]
        assert slot["current_run_minutes"] == line["current_run_minutes"]["value"]
    assert m["line_slots"]["flush_weekday"] == "friday" and m["line_slots"]["weekday"] == "thursday"


def test_same_inputs_give_byte_identical_output():
    a = json.dumps(run(), sort_keys=True, ensure_ascii=False)
    b = json.dumps(run(), sort_keys=True, ensure_ascii=False)
    assert a == b


def test_reported_and_timed_run_times_are_told_apart():
    m = run(f=farm(stand_in=False, fixture=False, label="test"))
    assert m["lines"][0]["current_run_minutes"]["source"] == "reported by the farm worker, not timed"
    assert m["lines"][1]["current_run_minutes"]["source"] == "timed by a teammate"


def test_week_view_keeps_given_and_needed_apart():
    v = week_view(farm(), weather(), FIXTURE, DAY)
    assert v["status"] == "advice"
    # needed: 7 x 500 crop, 7 x 166.67 leaching; given: 90 min x 5 l/min x 7 days
    assert v["needed_crop_l_per_palm"]["value"] == 3500
    assert v["needed_flush_l_per_palm"]["value"] == 1167
    assert v["given_now_l_per_palm"]["value"] == 3150
    assert v["advised_l_per_palm"]["value"] >= 3500 + 1167


# ------------------------------------------------------------------ the real constants file


def test_real_constants_are_all_checked_at_source():
    checked, missing = morning.check_constants(REAL)
    assert missing == [] and checked == len(REAL["constants"])
    for key, e in REAL["constants"].items():
        assert e["document"] and e["locator"] and e["checked_by_role"], key
        if e["document"].startswith("FAO") or e["document"].startswith("Open-Meteo"):
            assert e["url"].startswith("https://"), key


def test_real_constants_hold_the_values_read_at_source():
    c = REAL["constants"]
    assert c["crop_factor_date_palm"]["value"] == 0.95
    assert c["soil_ec_threshold_date_palm"]["value"] == 4.0
    assert c["soil_ec_table_max_date_palm"]["value"] == 21
    assert c["leaching_delivery"]["value"] == "weekly_flush"
    assert c["application_efficiency_default"]["value"] is None


def test_stand_in_farm_on_the_recorded_forecast():
    from engine.farms import load_farm
    from engine.weather import load_recording

    f = load_farm("F-00")
    w = load_recording("F-00", DAY)
    m = advise(f, w, REAL, DAY)
    assert m["status"] == "advice" and m["fixture"] is True
    assert [x["run_minutes"]["value"] for x in m["lines"]] == [185, 180]
    assert [x["flush_minutes"]["value"] for x in m["lines"]] == [290, 280]
