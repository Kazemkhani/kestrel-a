"""The home page tells Saqi's story in English and Arabic and links to the three pages, the code and the sources."""

import re
from pathlib import Path

from fastapi.testclient import TestClient

from server.app import app

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "web" / "index.html"


def test_home_page_links_and_lines():
    t = PAGE.read_text(encoding="utf-8")
    flat = " ".join(t.split())
    assert 'data-test="home"' in t and 'data-test="standin-band"' in t
    for href in ('href="/map/"', 'href="/card/F-00"', 'href="/talk"', 'href="https://github.com/Kazemkhani/saqi"'):
        assert href in t, href
    assert "Student prototype for the Tatweer Hackathon, Edition 2." in flat
    assert 'lang="ar"' in t and "ساقي" in t
    assert "brand/saqi-lockup-bilingual.svg" in t
    # The page loads nothing from outside: every outside address is a link a visitor may follow (the code and the
    # sources), never a script, a style, a font or a picture.
    assert not re.findall(r'src="https?://', t) and not re.findall(r'url\("?https?://', t)
    assert not re.findall(r'<link[^>]+href="https?://', t)
    c = TestClient(app)
    for rel in re.findall(r'(?:src|href)="(brand/[^"]+|art/[^"]+)"', t):
        assert (PAGE.parent / rel).is_file(), rel
    for path in re.findall(r'(?:src|href)="(/(?:s|vendor)/[^"]+)"', t):
        local = ROOT / "web" / path.lstrip("/") if path.startswith("/s/") else ROOT / path.lstrip("/")
        assert local.is_file(), path
    assert c.get("/card/assets/display-latin-800.woff2").status_code == 200


def test_the_story_says_each_step_with_its_source():
    flat = " ".join(PAGE.read_text(encoding="utf-8").split())
    # (b) the pain, from the real cluster bundle and EAD
    assert "76 of 263 palm squares near Mezaira'a are gone." in flat
    assert "about 20 times faster than rain refills it" in flat and "022021-Groundwater-Feature" in flat
    assert "around 8,000 farms across the emirate were abandoned due to high salinity, according to EAD." in flat
    # (c) the product: the recorded morning line in five languages, minutes from the recorded line
    for lang in ("ur", "bn", "ml", "ar", "en"):
        assert f'data-v="{lang}"' in flat and (ROOT / "web" / "story" / "voice" / f"morning-{lang}.mp3").is_file()
    for minutes in ("185", "180", "+290", "+280"):
        assert f">{minutes}<" in flat
    # (d) where the AI is, plainly
    assert "Where the AI is" in flat and "It never makes one up." in flat
    # the opening: the leader's words, verbatim from story/STORY-BRIEF.md, text only, credited, with the source
    assert ("The date palm legacy is fundamental to our identity and a duty inherited across generations. We are "
            "dedicated to keeping its heritage and practices active among our youth.") in flat
    assert "موروث النخلة جزء أصيل من هويتنا ومسؤولية تتوارثها الأجيال، ونحرص على أن تبقى معارفه وممارساته حاضرة في حياة أبنائنا." in flat
    assert "hamdan-bin-zayed-visits-5th-al-dhafra-dates-festival-in-madinat-zayed" in flat
    quote = flat[flat.index('id="quote"'):flat.index('id="loss"')]
    assert "<img" not in quote and "<video" not in quote, "a quote card, never a likeness"
    # the goals Saqi serves, never one it is part of
    assert "c2n1hu5-adafsa-outlines-agricultural-transformation" in flat and "not part of any government programme" in flat
    assert "Agentic" not in flat and "AI-agent" not in flat
    # (e) the national goal, with its source
    assert "UAE Water Security Strategy 2036" in flat and "u.ae/en/about-the-uae" in flat
    # the honesty notes live in one About panel
    about = flat[flat.index('id="about"'):]
    for line in ("not a salt measurement", "machine translated", "STAND-IN DATA, NOT A RESULT", "Saqi advises. The owner decides."):
        assert line.lower() in about.lower(), line


def test_the_story_lines_match_the_recorded_morning_line():
    import json

    lines = json.loads(re.search(r'id="voice-lines" type="application/json">(.*?)</script>',
                                 PAGE.read_text(encoding="utf-8"), re.S).group(1))
    recorded = json.loads((ROOT / "data" / "voice" / "F-00" / "2026-12-10.json").read_text(encoding="utf-8"))["lines"]
    assert set(lines) == set(recorded)
    for lang, line in lines.items():
        assert line["t"] == recorded[lang]["text"], lang
        assert len(line["c"]) == 4 and line["c"] == sorted(line["c"]) and line["c"][-1] < line["d"], lang


def test_every_english_line_has_its_arabic_twin():
    t = PAGE.read_text(encoding="utf-8")
    # The stand-in band and the footer line always say their English words; in Arabic they add the Arabic.
    always = re.search(r'data-test="standin-band">.*?</div>', t, re.S).group(0) + re.search(
        r'<footer class="site-foot">.*?</p>', t, re.S).group(0)
    assert t.count('data-l="en"') == t.count('data-l="ar"') - always.count('data-l="ar"')
    assert "—" not in t and "–" not in t, "no em or en dashes"
