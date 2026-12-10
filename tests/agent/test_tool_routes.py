"""The two tool routes: exact numbers for the stand-in farm, the same refusal for every farm the
caller may not see, no coordinates ever, and the switch from the contract stub to the calculator."""

import json

import pytest
from fastapi import FastAPI, Header, Query
from fastapi.testclient import TestClient

from agent import server as agent_server
from agent import stub_morning_line, tools
from server.app import app

client = TestClient(app)


def walk(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from walk(v, f"{path}.{k}")
            yield f"{path}.{k}", k
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from walk(v, f"{path}[{i}]")
    else:
        yield path, obj


def test_morning_line_gives_the_stub_minutes_exactly_for_the_stand_in():
    r = client.get("/api/agent/tools/get_morning_line", params={"farm": "F-00", "lang": "ur"})
    assert r.status_code == 200
    body = r.json()
    stub = stub_morning_line.morning_line("F-00", "ur")
    assert body["ok"] is True and body["status"] == "advice"
    assert [ln["run_minutes"] for ln in body["lines"]] == [ln["run_minutes"]["value"] for ln in stub["lines"]]
    assert body["flush"]["minutes_per_line"] == stub["flush"]["minutes_per_line"]["value"]
    assert body["stand_in"] is True and body["contract_stub"] is True and body["source"] == "contract stub"
    assert any("STAND-IN" in n for n in body["notes_for_saqi"])


@pytest.mark.parametrize("farm", ["F-07", "F-99"])
def test_a_real_or_unknown_farm_without_its_token_is_not_available(farm):
    for name, params in (("get_morning_line", {"farm": farm, "lang": "en"}), ("get_farm_history", {"farm": farm})):
        r = client.get(f"/api/agent/tools/{name}", params=params)
        assert r.status_code == 404
        body = r.json()
        assert body["ok"] is False and body["error"] == tools.NOT_AVAILABLE
        assert "farm card" in body["what_to_do"] and "Do not guess" in body["what_to_do"]
        assert "lines" not in body


def test_a_token_does_not_open_a_real_farm_while_only_the_stub_exists():
    r = client.get("/api/agent/tools/get_morning_line", params={"farm": "F-07", "lang": "en"},
                   headers={agent_server.FARM_TOKEN_HEADER: "a-real-looking-token"})
    assert r.status_code == 404 and r.json()["error"] == tools.NOT_AVAILABLE
    r = client.get("/api/agent/stub/morning-line", params={"farm": "F-07", "lang": "en"})
    assert r.status_code == 404


def test_bad_inputs_are_refused():
    assert client.get("/api/agent/tools/get_morning_line", params={"farm": "../x", "lang": "en"}).status_code == 400
    assert client.get("/api/agent/tools/get_morning_line", params={"farm": "F-00", "lang": "fr"}).status_code == 400
    assert client.get("/api/agent/tools/get_farm_history", params={"farm": "f00"}).status_code == 400


def test_farm_history_matches_the_map_bundles():
    body = client.get("/api/agent/tools/get_farm_history", params={"farm": "F-00"}).json()
    summary = json.loads((tools.ROOT / "cluster" / "summary.json").read_text())
    heads = {h["id"]: h["value"] for h in summary["headlines"]}
    n = body["neighbourhood"]
    assert n["stand_in"] is False and body["stand_in"] is True
    assert (n["cells"], n["steady_2025"], n["slipping_2025"], n["lost_by_2025"]) == (
        heads["cells"], heads["steady_2025"], heads["slipping_2025"], heads["lost_2025"])
    assert n["years"] == "1986 to 2025"
    assert [p["plot"] for p in body["farm_plots"]] == ["X-01"]
    assert body["screen_line"] == "Palm vigour from Landsat (satellite), not a salt measurement"


def test_no_tool_answer_carries_coordinates():
    answers = [client.get("/api/agent/tools/get_farm_history", params={"farm": "F-00"}).json(),
               client.get("/api/agent/tools/get_morning_line", params={"farm": "F-00", "lang": "en"}).json()]
    for body in answers:
        for path, value in walk(body):
            assert value not in ("geometry", "bbox", "coordinates", "lat", "lon", "latitude", "longitude"), path
            if isinstance(value, float):
                assert not (50 < value < 60 or 20 < value < 30), f"{path}={value} looks like a coordinate"


def test_view_refuses_rather_than_fills_a_gap():
    stub = stub_morning_line.morning_line("F-00", "en")
    stub["lines"][1]["run_minutes"] = {"value": None, "unit": "minutes"}
    view = tools.morning_line_view(stub)
    assert view["ok"] is False and "L2" in view["error"] and "lines" not in view
    assert tools.morning_line_view(None)["ok"] is False
    assert tools.morning_line_view({"status": "maybe"})["ok"] is False


def test_keep_usual_gives_no_minutes():
    path = tools.ROOT / "data" / "morning" / "F-00" / "2026-12-11.json"
    payload = json.loads(path.read_text())
    payload["farm"] = "F-00"
    view = tools.morning_line_view(payload)
    assert view["ok"] is True and view["status"] == "keep_usual"
    assert view["lines"] == [] and view["flush"] is None
    assert view["advice"].startswith("Keep your usual schedule")


def calculator_app(seen: dict) -> FastAPI:
    """A stand-in for wp/morning-line's route: stand-in farms open, real farms need token 'ok-token-1'."""
    test_app = FastAPI()

    @test_app.get("/api/morning-line")
    def morning_line(farm: str = Query(...), lang: str = Query(...), token: str | None = Query(None),
                     x_saqi_farm_token: str | None = Header(None)):
        seen.update(farm=farm, token=token, header=x_saqi_farm_token)
        if farm != "F-00" and token != "ok-token-1":
            return json_404()
        body = stub_morning_line.morning_line("F-00", lang)
        body.update(stub=False, fixture=farm == "F-00", farm=farm)
        return body

    test_app.include_router(agent_server.router)
    return test_app


def json_404():
    from fastapi.responses import JSONResponse
    return JSONResponse({"detail": "not found"}, status_code=404)


def test_the_real_calculator_route_is_used_when_present_and_gets_the_token():
    seen: dict = {}
    c = TestClient(calculator_app(seen))
    assert c.get("/api/agent/config").json()["morning_line_source"] == "calculator"
    r = c.get("/api/agent/tools/get_morning_line", params={"farm": "F-00", "lang": "bn"})
    assert r.status_code == 200 and r.json()["source"] == "calculator" and r.json()["contract_stub"] is False
    assert seen["token"] is None
    r = c.get("/api/agent/tools/get_morning_line", params={"farm": "F-03", "lang": "en"},
              headers={agent_server.FARM_TOKEN_HEADER: "ok-token-1"})
    assert r.status_code == 200 and r.json()["farm"] == "F-03" and r.json()["stand_in"] is False
    assert seen == {"farm": "F-03", "token": "ok-token-1", "header": "ok-token-1"}
    r = c.get("/api/agent/tools/get_morning_line", params={"farm": "F-03", "lang": "en"},
              headers={agent_server.FARM_TOKEN_HEADER: "wrong-token-9"})
    assert r.status_code == 404 and r.json()["error"] == tools.NOT_AVAILABLE
    seen.clear()
    r = c.get("/api/agent/tools/get_morning_line", params={"farm": "F-03", "lang": "en"})
    assert r.status_code == 404 and seen == {}  # no token: the calculator is not even asked
