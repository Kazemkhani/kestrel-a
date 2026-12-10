"""The farm card page builds in English and Arabic, with the brand, the four parts and the labels."""

import re

from fastapi.testclient import TestClient

from server.app import app

DAY = {"date": "2026-12-10"}


def page(lang):
    r = TestClient(app).get("/card/F-00", params={"lang": lang, **DAY})
    assert r.status_code == 200
    return r.text


def test_english_card(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    t = page("en")
    assert '<html lang="en" dir="ltr">' in t
    assert "STAND-IN DATA, NOT A RESULT" in t
    for test_id in ("farm-card", "card-palms", "card-water", "card-well", "card-satellite", "card-parts"):
        assert f'data-test="{test_id}"' in t
    assert "Palm vigour from Landsat (satellite), not a salt measurement." in t
    for word in ("Slipping", "Lost"):
        assert word in t
    assert "Needed: about" in t and "Given now: about" in t and "estimate:" in t
    assert "Reading: 3.4 dS/m" in t and "Severe" in t and "between 90% and 100% of yield potential" in t
    assert "Saqi advises. The owner decides." in t and "Student prototype for the Tatweer Hackathon" in t
    assert "Landsat" in t and "Open-Meteo" in t
    assert "<svg class=\"chart\"" in t and 'id="p1-bowl"' in t
    assert "Machine translated" not in t


def test_arabic_card_is_right_to_left_and_labelled(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    t = page("ar")
    assert '<html lang="ar" dir="rtl">' in t
    assert "بطاقة المزرعة" in t and "STAND-IN DATA, NOT A RESULT" in t
    assert "Machine translated, not yet checked by a native speaker" in t and "ترجمة آلية" in t
    assert 'class="chart"' in t and "direction: ltr" not in t  # the chart keeps years left to right via CSS
    # the banner: Arabic first, the English line on its own line below, never wrapped into the Arabic
    band = re.search(r'<div class="band" data-test="standin-band">(.*?)</div>', t).group(1)
    assert band == ('<span class="own">بيانات تجريبية، ليست نتيجة</span>'
                    '<span lang="en" dir="ltr" class="en">STAND-IN DATA, NOT A RESULT</span>')


def test_no_money_and_no_cause_of_decline(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    for lang in ("en", "ar"):
        t = page(lang).lower()
        assert not re.search(r"\b(aed|dirham|cost|price|money|salinity map|we know why)\b", t)


def test_fonts_and_styles_are_served_locally():
    c = TestClient(app)
    for name in ("card.css", "noto-sans-400.woff2", "noto-sans-arabic-400.woff2", "noto-sans-arabic-600.woff2"):
        assert c.get(f"/card/assets/{name}").status_code == 200
    assert c.get("/card/assets/../../engine/constants.json").status_code == 404
    assert c.get("/card/assets/secret.json").status_code == 404


def test_no_weather_still_builds_with_the_reason(monkeypatch):
    monkeypatch.setenv("OFFLINE", "1")
    t = TestClient(app).get("/card/F-00", params={"date": "2026-12-25"}).text
    assert "Saqi has no advice this week" in t and "Keep the usual schedule." in t
