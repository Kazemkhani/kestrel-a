"""The digital twin (web/s/twin.js) says only what Saqi's own sources say: the recorded morning line, the calculator's
minutes for 10 December 2026, and the real Landsat vigour of the five squares under the demo farm."""

import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from server.app import app

ROOT = Path(__file__).resolve().parents[2]
JS = (ROOT / "web" / "s" / "twin.js").read_text(encoding="utf-8")
FLAT = " ".join(JS.split())  # the formatter may wrap any line


def block(name: str) -> dict:
    """A JS object literal of plain strings (var NAME = { k: "...", ... }) as a dict."""
    body = re.search(r"var " + name + r" = \{(.*?)\n  \};", JS, re.S).group(1)
    return {k: v for k, v in re.findall(r'(\w+):\s*"((?:[^"\\]|\\.)*)"', body)}


def test_the_morning_line_is_the_recorded_one(monkeypatch):
    morning = block("MORNING")
    recorded = json.loads((ROOT / "data/voice/F-00/2026-12-10.json").read_text(encoding="utf-8"))["lines"]
    for lang, line in recorded.items():
        assert morning[lang] == line["text"], lang
    monkeypatch.setenv("OFFLINE", "1")
    hi = TestClient(app).get("/api/morning-line", params={"farm": "F-00", "lang": "hi", "date": "2026-12-10"}).json()
    assert morning["hi"] == hi["spoken"]["text"]
    for lang in ("ml", "ur", "bn", "ar"):
        assert (ROOT / "web/story/voice" / f"morning-{lang}.mp3").is_file()
    assert re.search(r'k: "hi",.*?clip: "ur"', FLAT)


def test_every_spoken_answer_keeps_the_calculators_numbers():
    for name in ("ASK", "ANSWER", "SAFE"):
        lines = block(name)
        assert set(lines) == {"ml", "hi", "ur", "bn", "ar", "en"}, name
    for lang, text in block("ANSWER").items():
        assert re.findall(r"\d+", text) == ["1", "185", "2", "180"], lang
    for lang, text in block("SAFE").items():
        assert not re.findall(r"\d", text), lang  # no numbers on a day without numbers


def test_the_forty_years_are_the_farms_own_squares():
    vig = {p["plot_id"]: p for p in json.loads((ROOT / "cluster/vigour.json").read_text(encoding="utf-8"))["plots"]}
    farm = json.loads((ROOT / "fixtures/farms/F-00.json").read_text(encoding="utf-8"))
    cells = re.findall(r'id: "(C-\d+)", state: "(\w+)", since: (\d+), v: \[(.*?)\]', FLAT)
    assert [c[0] for c in cells] == farm["cells"]
    for cid, state, since, values in cells:
        p = vig[cid]
        assert (state, int(since)) == (p["label"]["state"], p["label"]["since_year"]), cid
        want = [None if v is None else round(v, 3) for v in p["series"]["values"]]
        got = [None if v.strip() == "null" else float(v) for v in values.strip().rstrip(",").split(",")]
        assert got == want, cid


def test_the_calculators_inputs_and_the_week(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    m = TestClient(app).get("/api/morning-line", params={"farm": "F-00", "lang": "en", "date": "2026-12-10"}).json()
    assert f'{m["inputs"]["et0_mm"]["value"]} mm' in JS
    assert f'{m["lines"][0]["flow_per_palm_l_per_min"]["value"]} L/min' in JS
    runs = [ln["run_minutes"]["value"] for ln in m["lines"]]
    flush = [ln["flush_minutes"]["value"] for ln in m["lines"]]
    assert runs == [185, 180] and flush == [290, 280]
    card = TestClient(app).get("/card/F-00", params={"lang": "en", "date": "2026-12-10"}).text
    assert "about 2,649 litres each" in card and '"2,649"' not in JS and "<b class=\"num\">2,649</b>" in JS


def test_the_twin_page_is_served_with_both_languages():
    r = TestClient(app).get("/twin/")
    assert r.status_code == 200
    t = " ".join(r.text.split())
    assert "data-twin" in t and "/s/twin.js" in t and "/s/twin.css" in t
    assert "Demo farm for the Tatweer Hackathon; today's minutes follow the live weather." in t
    assert t.count('data-l="en"') == t.count('data-l="ar"') - 2  # the footer's two lines always keep their English
    assert "STAND-IN" not in t and "—" not in t and "–" not in t
