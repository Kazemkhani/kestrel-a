"""The water ledger: litres from minutes and the bucket test, advice kept as it was, corrections, totals,
roles (the young recorder among them), and no name ever written. No network: the calculator is replaced."""

from __future__ import annotations

import csv
import json
from datetime import date, datetime

import pytest

from engine import ledger
from engine.farms import load_farm
from engine.weather import UAE

NOW = datetime(2026, 12, 15, 9, 0, tzinfo=UAE)
NO_ADVICE = (None, "Saqi gave no advice that day (no_weather)")


@pytest.fixture(autouse=True)
def private_ledger(tmp_path, monkeypatch):
    monkeypatch.setenv("SAQI_LEDGER_DIR", str(tmp_path))
    monkeypatch.setattr(ledger, "clock", lambda: NOW)

    def refuse(*a, **k):
        raise AssertionError("a test tried to open a network connection")

    monkeypatch.setattr("socket.socket.connect", refuse)


@pytest.fixture()
def farm():
    return load_farm("F-00")


def entry(farm, day="2026-12-14", line="L1", minutes=120, by="young_recorder", advised=NO_ADVICE, **kw):
    return ledger.add(farm, ledger.make_entry(farm, date.fromisoformat(day), line, minutes, by, advised=advised, **kw))


def test_litres_are_minutes_times_the_bucket_test_flow_per_palm_times_palms(farm):
    e = entry(farm)
    line = ledger.line_of(farm, "L1")
    catches = line["bucket_test"]["catches"]
    per_emitter = sum(c["litres"] / c["seconds"] * 60 for c in catches) / len(catches)
    expected = 120 * per_emitter * line["emitters_per_palm"] * line["palms"]
    assert e["litres"] == pytest.approx(expected, abs=0.1)
    assert e["palms"] == 30 and "bucket test on 2026-12-09" in e["litres_how"]


def test_a_meter_reading_wins_over_the_estimate(farm):
    e = entry(farm, how="meter", meter_litres=6500)
    assert e["litres"] == 6500 and e["litres_how"] == "read from a water meter"


def test_the_advice_of_the_day_is_kept_on_the_entry(farm):
    e = entry(farm, advised=(105, "Saqi calculator, morning line for 2026-12-14"))
    assert e["advised_minutes"] == 105
    assert e["advised_litres"] == pytest.approx(e["litres"] * 105 / 120, abs=0.2)


def test_the_entry_keeps_a_role_and_never_a_name(farm):
    e = entry(farm, by="young_recorder")
    assert e["recorded_by_role"] == "young_recorder"
    assert set(e) == {"format", "entry_id", "farm_id", "date", "line_id", "minutes_run", "how", "recorded_by_role",
                      "palms", "flow_per_palm_l_per_min", "litres", "litres_how", "advised_minutes", "advised_how",
                      "advised_litres", "recorded_at", "corrects", "stand_in", "source"}
    assert e["stand_in"] is True and e["source"].startswith("STAND-IN")


@pytest.mark.parametrize("kw, message", [
    ({"by": "grandson"}, "--by"),
    ({"minutes": -5}, "minutes"),
    ({"minutes": 2000}, "minutes"),
    ({"line": "L9"}, "no line"),
    ({"day": "2026-12-16"}, "future"),
    ({"how": "meter"}, "--meter-litres"),
    ({"corrects": "000000000000"}, "no entry"),
])
def test_a_wrong_entry_is_refused_and_nothing_is_written(farm, kw, message):
    with pytest.raises(ledger.LedgerError, match=message):
        entry(farm, **kw)
    assert ledger.read(farm) == []


def test_a_correction_replaces_the_old_entry_in_every_total_and_both_stay_in_the_file(farm):
    wrong = entry(farm, minutes=210)
    entry(farm, minutes=120, corrects=wrong["entry_id"])
    assert len(ledger.read(farm)) == 2
    (kept,) = ledger.standing(ledger.read(farm))
    assert kept["minutes_run"] == 120
    s = ledger.summarise(ledger.read(farm))
    assert s["periods"][0]["runs"] == 1


def test_totals_by_week_start_on_saturday_and_compare_with_advice_only_where_there_was_some(farm):
    entry(farm, day="2026-12-12", minutes=100, advised=(90, "x"))  # Saturday
    entry(farm, day="2026-12-14", minutes=100)  # Monday, same week, no advice that day
    entry(farm, day="2026-12-11", line="L2", minutes=100, by="worker", advised=(100, "x"))  # Friday, week before
    s = ledger.summarise(ledger.read(farm), by="week")
    assert [p["period"] for p in s["periods"]] == ["2026-12-05", "2026-12-12"]
    this_week = s["periods"][1]
    assert this_week["runs"] == 2 and this_week["days_recorded"] == 2 and this_week["runs_with_advice"] == 1
    one_run = ledger.read(farm)[0]["litres"]
    assert this_week["over_advice_litres"] == pytest.approx(one_run - one_run * 90 / 100, abs=0.2)
    assert s["periods"][0]["over_advice_litres"] == 0
    assert s["entries_by_role"] == {"owner": 0, "worker": 1, "team": 0, "young_recorder": 2}


def test_totals_by_month_and_a_date_window(farm):
    entry(farm, day="2026-11-30")
    entry(farm, day="2026-12-01")
    entry(farm, day="2026-12-02")
    s = ledger.summarise(ledger.read(farm), by="month", frm="2026-12-01")
    assert [(p["period"], p["runs"]) for p in s["periods"]] == [("2026-12", 2)]


def test_the_command_adds_shows_and_writes_a_csv(farm, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(ledger, "advised_minutes", lambda *a: NO_ADVICE)
    assert ledger.main(["add", "--farm", "F-00", "--date", "2026-12-14", "--line", "L1", "--minutes", "120",
                        "--by", "young_recorder"]) == 0
    assert "LEDGER F-00 2026-12-14 L1 120 min" in capsys.readouterr().out
    out = tmp_path / "water.csv"
    assert ledger.main(["show", "--farm", "F-00", "--by", "week", "--csv", str(out)]) == 0
    text = capsys.readouterr().out
    assert "STAND-IN DATA, NOT A RESULT" in text and "young recorder 1" in text
    rows = list(csv.DictReader(out.open(encoding="utf-8")))
    assert len(rows) == 1 and rows[0]["recorded_by_role"] == "young_recorder"
    assert ledger.main(["show", "--farm", "F-00", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["total_litres"] > 0


def test_the_command_explains_a_bad_date_instead_of_crashing(capsys):
    assert ledger.main(["add", "--farm", "F-00", "--date", "14/12", "--line", "L1", "--minutes", "1",
                        "--by", "owner"]) == 2
    assert "2026-12-14" in capsys.readouterr().err


def test_a_real_farm_is_kept_under_private_and_the_stand_in_under_var(farm, monkeypatch):
    monkeypatch.delenv("SAQI_LEDGER_DIR")
    assert ledger.ledger_path(farm).parts[-3:] == ("var", "ledger", "F-00.jsonl")
    assert ledger.ledger_path({"farm_id": "F-01"}).parts[-3:] == ("private", "ledger", "F-01.jsonl")


def test_the_morning_line_saved_that_day_is_the_advice_on_record(monkeypatch):
    saved = {"status": "advice", "flush": {"day": "2026-12-11"},
             "lines": [{"line_id": "L1", "run_minutes": {"value": 150}, "flush_minutes": {"value": 270}}]}
    monkeypatch.setattr(ledger, "saved_morning", lambda farm_id, day: saved)
    monkeypatch.setattr("engine.morning.run_for", lambda *a, **k: pytest.fail("the calculator was asked"))
    assert ledger.advised_minutes("F-00", date(2026, 12, 10), "L1")[0] == 150
    assert ledger.advised_minutes("F-00", date(2026, 12, 11), "L1")[0] == 420  # the flush day adds the flush
    assert ledger.advised_minutes("F-00", date(2026, 12, 10), "L7")[0] is None
