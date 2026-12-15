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
    assert 'data-test="home"' in t and 'data-test="demo-note"' in t and "STAND-IN" not in t
    assert 'data-test="twin"' in t and 'data-twin' in t and "/s/twin.js" in t and "Al Mariah farm" in t
    for href in ('href="/map/"', 'href="/card/F-00"', 'href="/talk"', 'href="https://github.com/Kazemkhani/kestrel-a"'):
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
    assert "around 8,000 farms across the emirate were abandoned due to high salinity, according to ead." in flat.lower()
    # (c) the product: the recorded morning line in five languages, minutes from the recorded line
    for lang in ("ur", "bn", "ml", "ar", "en"):
        assert f'data-v="{lang}"' in flat and (ROOT / "web" / "story" / "voice" / f"morning-{lang}.mp3").is_file()
    # Hindi plays the Urdu clip, its words written in Devanagari, and the page says so
    assert 'data-v="hi"' in flat and '"clip": "ur"' in flat
    assert "The Hindi button plays the Urdu recording" in flat
    for minutes in ("185", "180", "+290", "+280"):
        assert f">{minutes}<" in flat
    # Talk to Saqi listens in six languages, Hindi among them
    assert "Urdu, Hindi, Bengali, Malayalam, Arabic or English." in flat and "in six languages" in flat
    # (d) where the AI is, plainly
    assert "Where the AI is" in flat and "It never makes one up." in flat
    # the opening: the leader's words, verbatim from story/STORY-BRIEF.md (the key phrase only wrapped for its
    # hand-drawn mark), credited, with the source
    words = re.sub(r"<[^>]+>", "", flat)
    assert ("The date palm legacy is fundamental to our identity and a duty inherited across generations. We are "
            "dedicated to keeping its heritage and practices active among our youth.") in words
    assert "موروث النخلة جزء أصيل من هويتنا ومسؤولية تتوارثها الأجيال، ونحرص على أن تبقى معارفه وممارساته حاضرة في حياة أبنائنا." in words
    assert "hamdan-bin-zayed-visits-5th-al-dhafra-dates-festival-in-madinat-zayed" in flat
    # The official photograph, with Amir's permission of 10 December 2026: one picture, the Media Office's own
    # frame, credited on the page, recorded in LIBRARIES.md; never a drawn, generated or moving likeness.
    quote = flat[flat.index('id="quote"'):flat.index('id="loss"')]
    assert quote.count("<img") == 1 and "<video" not in quote and "<canvas" not in quote
    assert "art/hamdan-bin-zayed-dates-festival-2026-10-23-800.webp" in quote
    assert "Photo: Abu Dhabi Media Office" in quote and "Abu Dhabi Media Office" in (ROOT / "LIBRARIES.md").read_text()
    # the goals Saqi serves, never one it is part of
    assert "c2n1hu5-adafsa-outlines-agricultural-transformation" in flat and "not part of any government programme" in flat
    assert "Agentic" not in flat and "AI-agent" not in flat
    # (e) the national goal, with its source
    assert "UAE Water Security Strategy 2036" in flat and "u.ae/en/about-the-uae" in flat
    # the honesty notes live in one About panel
    about = flat[flat.index('id="about"'):]
    for line in ("not a salt measurement", "machine translated", "our demo farm", "Saqi advises. The owner decides."):
        assert line.lower() in about.lower(), line


def test_the_story_lines_match_the_recorded_morning_line():
    import json

    lines = json.loads(re.search(r'id="voice-lines" type="application/json">(.*?)</script>',
                                 PAGE.read_text(encoding="utf-8"), re.S).group(1))
    recorded = json.loads((ROOT / "data" / "voice" / "F-00" / "2026-12-10.json").read_text(encoding="utf-8"))["lines"]
    own = {lang: line for lang, line in lines.items() if "clip" not in line}
    assert set(own) == set(recorded)
    for lang, line in own.items():
        assert line["t"] == recorded[lang]["text"], lang
    for lang, line in lines.items():
        assert len(line["c"]) == 4 and line["c"] == sorted(line["c"]) and line["c"][-1] < line["d"], lang
    # A language that borrows another's clip (Hindi plays the Urdu one) says the same numbers, with its timings
    for lang, line in lines.items():
        if "clip" in line:
            src = lines[line["clip"]]
            assert "clip" not in src and (line["d"], line["c"]) == (src["d"], src["c"]), lang
            assert re.findall(r"\d+", line["t"]) == re.findall(r"\d+", src["t"]), lang


def test_every_english_line_has_its_arabic_twin():
    t = PAGE.read_text(encoding="utf-8")
    # The footer's demo line and prototype line always say their English words; in Arabic they add the Arabic.
    always = re.search(r'<footer class="site-foot">.*?</p>\s*<p>.*?</p>', t, re.S).group(0)
    assert t.count('data-l="en"') == t.count('data-l="ar"') - always.count('data-l="ar"')
    assert "—" not in t and "–" not in t, "no em or en dashes"


def test_the_generic_card_layout_is_gone():
    """docs/DESIGN-DOCTRINE.md section 7: no eyebrow labels, no callout borders, no boxed goals, no per-card Source
    lines on the home page; every source sits in the one drawer."""
    t = PAGE.read_text(encoding="utf-8")
    assert 'class="eyebrow' not in t and "text-transform: uppercase" not in t
    assert "border-inline-start: 4px" not in t and "border-left:" not in t
    assert 'class="src"' not in t and ">Source:" not in t and ">Sources:" not in t
    drawer = t[t.index('id="sources"'):t.index("</details>", t.index('id="sources"'))]
    for url in ("022021-Groundwater-Feature", "c2n1hu5-adafsa", "the-uae-water-security-strategy-2036", "80074.pdf"):
        assert url in drawer, url
