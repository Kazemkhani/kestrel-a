"""The two tool routes: the calculator's numbers exactly for the stand-in farm, the same refusal for
every farm the caller may not see, a real farm only with its own key or the owner's session, and
no coordinates ever. Offline: the calculator reads its recorded weather (OFFLINE=1)."""

import copy
import json
import shutil

import pytest
from fastapi.testclient import TestClient

from agent import server as agent_server
from agent import tools
from engine import farms
from engine.weather import FIXTURE_DIR, LIVE_DIR, record_name
from server.access import TOKEN_HEADER, cookie_name, issue_link_code, issue_token
from server.app import app

DAY = "2026-12-10"
STANDIN = json.loads((farms.STANDIN_DIR / "F-00.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")


@pytest.fixture
def real_farm(tmp_path, monkeypatch):
    """A real farm F-01 in a temporary private registry, with the stand-in's recorded weather."""
    monkeypatch.setenv("SAQI_FARMS_DIR", str(tmp_path))
    p = copy.deepcopy(STANDIN)
    p.update(farm_id="F-01", stand_in=False, fixture=False, label="test farm, not committed", consent_tier=1)
    p["location"] = dict(p["location"], lon=53.7311, lat=23.0911, location_public=False)
    (tmp_path / "F-01.json").write_text(json.dumps(p), encoding="utf-8")
    LIVE_DIR.mkdir(parents=True, exist_ok=True)
    record = LIVE_DIR / record_name("F-01", DAY)
    shutil.copy(FIXTURE_DIR / record_name("F-00", DAY), record)
    yield issue_token("F-01")
    record.unlink(missing_ok=True)


def tool(name, headers=None, cookies=None, **params):
    c = TestClient(app)
    for k, v in (cookies or {}).items():
        c.cookies.set(k, v)
    return c.get(f"/api/agent/tools/{name}", params=params, headers=headers or {})


def walk(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield f"{path}.{k}", k
            yield from walk(v, f"{path}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{path}[{i}]")
    else:
        yield path, obj


def assert_no_coordinates(body):
    for path, value in walk(body):
        assert value not in ("geometry", "bbox", "coordinates", "lat", "lon", "point_sent", "grid_point_used",
                             "location", "cells", "weather"), path
        if isinstance(value, float):
            assert not (50 < value < 60 or 20 < value < 30), f"{path}={value} looks like a coordinate"
        if isinstance(value, str):
            assert "53.7" not in value and "23.0" not in value, path


def test_morning_line_gives_the_calculators_minutes_exactly():
    calc = TestClient(app).get("/api/morning-line", params={"farm": "F-00", "lang": "ur", "date": DAY}).json()
    body = tool("get_morning_line", farm="F-00", lang="ur", date=DAY).json()
    assert body["ok"] is True and body["status"] == calc["status"] == "advice"
    assert [ln["run_minutes"] for ln in body["lines"]] == [ln["run_minutes"]["value"] for ln in calc["lines"]]
    assert [ln["flush_minutes"] for ln in body["lines"]] == [ln["flush_minutes"]["value"] for ln in calc["lines"]]
    assert [ln["usual_minutes"] for ln in body["lines"]] == [ln["current_run_minutes"]["value"] for ln in calc["lines"]]
    assert body["flush"]["date"] == calc["flush"]["day"] and body["day"] == calc["line_slots"]["day_name_en"]
    assert body["say_this"] == calc["spoken"]["text"] and body["say_this_machine_translated"] is True
    assert body["stand_in"] is True and any("STAND-IN" in n for n in body["notes_for_saqi"])
    assert_no_coordinates(body)


@pytest.mark.parametrize("farm", ["F-07", "F-99"])
def test_an_unknown_farm_is_not_available_and_points_to_the_farm_card(farm):
    for name, params in (("get_morning_line", {"farm": farm, "lang": "en"}), ("get_farm_history", {"farm": farm})):
        r = tool(name, **params)
        assert r.status_code == 404
        body = r.json()
        assert body["ok"] is False and body["error"] == tools.NOT_AVAILABLE
        assert "farm card" in body["what_to_do"] and "Do not guess" in body["what_to_do"]
        assert "lines" not in body


def test_a_real_farm_without_its_key_gets_the_data_not_available_path(real_farm):
    r = tool("get_morning_line", farm="F-01", lang="en", date=DAY)
    assert r.status_code == 404
    body = r.json()
    assert body == tools.not_available("get_morning_line", "F-01")
    assert body["what_to_do"].startswith("Data not available") and "farm card" in body["what_to_do"]
    wrong = tool("get_morning_line", headers={TOKEN_HEADER: "not-the-farm-key-123"}, farm="F-01", lang="en", date=DAY)
    assert wrong.status_code == 404 and wrong.json() == body  # the same answer: no probing
    assert tool("get_farm_history", headers={TOKEN_HEADER: real_farm}, farm="F-01").status_code == 404


def test_a_real_farm_with_its_key_or_owner_session_is_answered_without_its_location(real_farm):
    r = tool("get_morning_line", headers={TOKEN_HEADER: real_farm}, farm="F-01", lang="en", date=DAY)
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    body = r.json()
    assert body["farm"] == "F-01" and body["stand_in"] is False and body["lines"]
    assert_no_coordinates(body)
    assert real_farm not in r.text


def test_bad_inputs_are_refused():
    assert tool("get_morning_line", farm="../x", lang="en").status_code == 400
    assert tool("get_morning_line", farm="F-00", lang="fr").status_code == 400
    assert tool("get_morning_line", farm="F-00", lang="en", date="tomorrow").status_code == 400
    assert tool("get_farm_history", farm="f00").status_code == 400


def test_farm_history_matches_the_map_bundles():
    body = tool("get_farm_history", farm="F-00").json()
    summary = json.loads((tools.ROOT / "cluster" / "summary.json").read_text())
    heads = {h["id"]: h["value"] for h in summary["headlines"]}
    n = body["neighbourhood"]
    assert n["stand_in"] is False and body["stand_in"] is True
    assert (n["cell_count"], n["steady_2025"], n["slipping_2025"], n["lost_by_2025"]) == (
        heads["cells"], heads["steady_2025"], heads["slipping_2025"], heads["lost_2025"])
    assert n["years"] == "1986 to 2025"
    assert [p["plot"] for p in body["farm_plots"]] == ["X-01"]
    assert body["screen_line"] == "Palm vigour from Landsat (satellite), not a salt measurement"
    assert_no_coordinates(body)


def test_view_refuses_rather_than_fills_a_gap():
    calc = TestClient(app).get("/api/morning-line", params={"farm": "F-00", "lang": "en", "date": DAY}).json()
    calc["lines"][1]["run_minutes"] = {"value": None, "unit": "minutes"}
    view = tools.morning_line_view(calc)
    assert view["ok"] is False and "L2" in view["error"] and "lines" not in view
    assert tools.morning_line_view(None)["ok"] is False
    assert tools.morning_line_view({"status": "maybe"})["ok"] is False


def test_keep_usual_gives_no_minutes():
    view = tools.morning_line_view({"farm_code": "F-00", "status": "keep_usual", "stand_in": True,
                                    "safety": {"reason": "the well reading is older than 30 days"},
                                    "lines": [{"line_id": "L1", "run_minutes": {"value": 40}}]})
    assert view["ok"] is True and view["status"] == "keep_usual"
    assert view["lines"] == [] and view["flush"] is None
    assert view["advice"].startswith("Keep your usual schedule")


def test_config_names_the_calculator_and_only_the_stand_in():
    c = TestClient(app).get("/api/agent/config").json()
    assert c["morning_line_source"] == "calculator"
    assert c["stand_in_farms"] == ["F-00"] and c["farm"] == "F-00"
    assert agent_server.FARM_TOKEN_HEADER == TOKEN_HEADER


def test_the_owners_session_from_the_card_link_opens_the_tool_too(real_farm):
    code = issue_link_code("F-01")
    r = TestClient(app, follow_redirects=False).get("/card/F-01", params={"code": code})
    session = r.headers["set-cookie"].split(";")[0].split("=", 1)[1]
    ok = tool("get_morning_line", cookies={cookie_name("F-01"): session}, farm="F-01", lang="en", date=DAY)
    assert ok.status_code == 200 and ok.json()["farm"] == "F-01" and session not in ok.text
    other = tool("get_morning_line", cookies={cookie_name("F-01"): session}, farm="F-02", lang="en", date=DAY)
    assert other.status_code == 404


@pytest.mark.parametrize("day", ["2026-13-40", "2026-02-30", "2026-00-10"])
def test_a_date_that_does_not_exist_is_the_callers_mistake_not_an_outage(day):
    r = tool("get_morning_line", farm="F-00", lang="en", date=day)
    assert r.status_code == 400 and r.json()["error"] == "date looks like 2026-12-10"


@pytest.mark.parametrize("farm", ["A-01", "Z-99", "X-00"])
def test_farm_codes_follow_the_engine_rule(farm):
    assert tool("get_morning_line", farm=farm, lang="en").status_code == 400
    assert tool("get_farm_history", farm=farm).status_code == 400


def test_the_phone_agent_offers_every_language_the_calculator_speaks():
    phone = json.loads((agent_server.HERE.parent / "phone" / "spec" / "agent.json").read_text(encoding="utf-8"))
    hook = json.loads((agent_server.HERE.parent / "phone" / "spec" / "tools" / "get_morning_line.webhook.json")
                      .read_text(encoding="utf-8"))
    langs = set(agent_server.LANGS)
    assert set(phone["conversation_config"]["language_presets"]) | {"en"} == langs
    assert set(_lang_enum(hook)) == langs


def _lang_enum(node):
    """The enum of the first "lang" parameter in a tool spec."""
    if isinstance(node, dict):
        if isinstance(node.get("lang"), dict) and "enum" in node["lang"]:
            return node["lang"]["enum"]
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            found = _lang_enum(child)
            if found:
                return found
    return None
