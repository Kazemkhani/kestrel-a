"""GET /api/morning-line on the stand-in farm, offline, from the recorded forecast."""

from fastapi.testclient import TestClient

from server.app import app

LANGS = ("ur", "hi", "bn", "ml", "ar", "en")


def get(monkeypatch, **params):
    monkeypatch.setenv("OFFLINE", "1")
    return TestClient(app).get("/api/morning-line", params=params)


def test_schema_on_the_recorded_day(monkeypatch):
    r = get(monkeypatch, farm="F-00", lang="ur", date="2026-12-10")
    assert r.status_code == 200
    j = r.json()
    for key in ("status", "lines", "flush", "inputs", "outputs", "working", "safety", "line_slots", "sources",
                "spoken", "label", "fixture", "credit_lines", "audio"):
        assert key in j, key
    assert j["status"] == "advice"
    assert j["fixture"] is True and j["label"] == "STAND-IN DATA, NOT A RESULT"
    assert [x["line_id"] for x in j["lines"]] == ["L1", "L2"]
    for x in j["lines"]:
        for k in ("run_minutes", "flush_minutes", "current_run_minutes", "flow_per_palm_l_per_min"):
            n = x[k]
            assert {"value", "unit", "kind", "source"} <= set(n)
        assert x["run_minutes"]["kind"] == "simulated" and x["run_minutes"]["assumption"]
        assert x["run_minutes"]["value"] % 5 == 0
    assert j["flush"]["day"] == "2026-12-11" and j["flush"]["day_name_en"] == "Friday"
    assert j["spoken"]["numbers_match"] is True and j["spoken"]["machine_translated"] is True
    assert all(s["url"] or s["document"] for s in j["sources"])


def test_every_language_answers(monkeypatch):
    for lang in LANGS:
        j = get(monkeypatch, farm="F-00", lang=lang, date="2026-12-10").json()
        assert j["spoken"]["lang"] == lang and j["spoken"]["text"]


def test_unknown_farm_and_bad_language(monkeypatch):
    assert get(monkeypatch, farm="F-77", lang="ur").status_code == 404
    assert get(monkeypatch, farm="../etc", lang="ur").status_code == 404
    assert get(monkeypatch, farm="F-00", lang="fr").status_code == 422
    assert get(monkeypatch, farm="F-00", lang="ur", date="tomorrow").status_code == 422


def test_no_forecast_means_keep_usual(monkeypatch):
    j = get(monkeypatch, farm="F-00", lang="en", date="2026-12-25").json()
    assert j["status"] == "keep_usual"
    assert j["lines"] == [] and j["outputs"]["run_minutes"]["value"] is None
    assert j["spoken"]["text"].startswith("Good morning. Today, keep your usual schedule.")


def test_farm_level_minutes_are_the_longest_line_never_null_on_an_advice_day(monkeypatch):
    j = get(monkeypatch, farm="F-00", lang="en", date="2026-12-10").json()
    runs = {x["line_id"]: x["run_minutes"]["value"] for x in j["lines"]}
    flushes = {x["line_id"]: x["flush_minutes"]["value"] for x in j["lines"]}
    assert len(set(runs.values())) > 1, "the stand-in's lines differ, which is the case this covers"
    out = j["outputs"]
    assert out["run_minutes"]["value"] == max(runs.values())
    assert out["run_minutes"]["line_id"] == max(runs, key=runs.get)
    assert "longest line" in out["run_minutes"]["assumption"] and "why_missing" not in out["run_minutes"]
    assert out["flush_minutes"]["value"] == max(flushes.values())
    assert out["flush_minutes"]["line_id"] == max(flushes, key=flushes.get)
    assert j["calculator_version"] == "morning-1"  # filled, not removed: the contract keeps its fields


def test_the_voice_tool_and_the_card_still_read_per_line_minutes(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    c = TestClient(app)
    calc = c.get("/api/morning-line", params={"farm": "F-00", "lang": "en", "date": "2026-12-10"}).json()
    tool = c.get("/api/agent/tools/get_morning_line", params={"farm": "F-00", "lang": "en", "date": "2026-12-10"}).json()
    assert [ln["run_minutes"] for ln in tool["lines"]] == [ln["run_minutes"]["value"] for ln in calc["lines"]]
    card = c.get("/card/F-00", params={"lang": "en", "date": "2026-12-10"})
    assert card.status_code == 200 and 'data-test="card-water"' in card.text and "Your palms need about" in card.text
