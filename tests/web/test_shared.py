"""The shared design layer (web/s/) that every page wears, and the home page's story data.

Every page links the same stylesheet and script, so the header, the type, the motion and the About panel are the
same everywhere; the display face and the motion library are served from this site with their licences listed;
and the forty-year grid on the home page is rebuilt from the real cluster bundle on every run.
"""

import importlib.util
import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from server.app import app

ROOT = Path(__file__).resolve().parents[2]


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_story_grid_is_made_from_the_cluster_bundle_and_is_current():
    story = load("story_data")
    built = story.build()
    on_disk = json.loads((ROOT / "web" / "story" / "cells.json").read_text(encoding="utf-8"))
    assert on_disk == built, "web/story/cells.json is stale: run scripts/story_data.py"
    summary = json.loads((ROOT / "cluster" / "summary.json").read_text(encoding="utf-8"))
    heads = {h["id"]: h["value"] for h in summary["headlines"]}
    assert len(built["cells"]) == built["cells_total"] == heads["cells"] == 263
    assert built["lost_by_year"][-1] == built["lost_2025"] == heads["lost_2025"] == 76
    assert built["years"][0] == 1986 and built["years"][-1] == 2025
    assert all(len(c["v"]) == len(built["years"]) and c["v"].isdigit() for c in built["cells"])
    c143 = next(c for c in built["cells"] if c["id"] == "C-143")
    assert c143["s"] == "lost" and max(c143["v"]) == "9" and c143["v"][-1] in "01", "green once, bare by 2025"


def test_every_page_wears_the_shared_layer():
    c = TestClient(app)
    pages = {
        "home": (ROOT / "web" / "index.html").read_text(encoding="utf-8"),
        "map": (ROOT / "web" / "map" / "index.html").read_text(encoding="utf-8"),
        "talk": c.get("/talk").text,
        "card-en": c.get("/card/F-00?lang=en&date=2026-12-10").text,
        "card-ar": c.get("/card/F-00?lang=ar&date=2026-12-10").text,
    }
    for name, html in pages.items():
        assert 'href="/s/saqi.css"' in html and 'src="/s/saqi.js"' in html, name
        assert 'class="site-head"' in html and 'id="about"' in html and "data-about" in html, name
        assert "Student prototype for the Tatweer Hackathon, Edition 2" in " ".join(html.split()), name
    assert '<meta name="saqi-lang" content="server">' in pages["card-ar"] and 'href="?lang=en"' in pages["card-ar"]


def test_display_face_and_motion_tokens():
    css = (ROOT / "web" / "s" / "saqi.css").read_text(encoding="utf-8")
    for token in ("--display:", "--ease-out:", "--ease-step:", "--dur-press:", "--dur-reveal:", "--frame:"):
        assert token in css, token
    assert "@view-transition" in css and "prefers-reduced-motion: reduce" in css
    c = TestClient(app)
    for font in re.findall(r'url\("([^"]+)"\)', css):
        assert font.startswith("/card/assets/") and c.get(font).status_code == 200, font
    assert "Baloo Bhaijaan 2" in (ROOT / "docs" / "DESIGN.md").read_text(encoding="utf-8")


def test_new_vendored_files_carry_licences_and_are_listed():
    libraries = (ROOT / "LIBRARIES.md").read_text(encoding="utf-8")
    for folder in ("baloo-bhaijaan-2-5.3.1", "gsap-3.15.1"):
        d = ROOT / "vendor" / folder
        assert any(p.name.upper().startswith("LICENSE") for p in d.iterdir()), folder
        name, version = folder.rsplit("-", 1)
        assert version in libraries, folder
    assert "Baloo Bhaijaan 2" in libraries and "GSAP" in libraries and "Standard" in libraries


def test_the_doctrine_is_in_the_repository_for_every_assistant():
    doctrine = (ROOT / "docs" / "DESIGN-DOCTRINE.md").read_text(encoding="utf-8")
    assert "Show, don't write" in doctrine and "Mobile first" in doctrine
    for name in ("CLAUDE.md", "AGENTS.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "docs/DESIGN-DOCTRINE.md" in text and "screenshot" in text.lower(), name
