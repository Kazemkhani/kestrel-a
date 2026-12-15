"""The design pass in a real browser (docs/DESIGN.md): every page at 390 x 844 and 1440 x 900.

Each page must fit the screen without sideways scroll, keep its controls at least 44 px tall, give every picture
its size and alt text, stay under 600 KB on the wire (map tiles aside) and keep its honesty lines. Screenshots go
to var/screens/design/ for a person to look at. On macOS, where the references in tests/web/screens/ were made,
each screenshot is also compared with its reference; SAQI_UPDATE_SCREENS=1 writes new references after a
deliberate design change. Other systems draw fonts a little differently, so there the comparison is skipped and
the layout checks still run.

Serves web/ as written (never a stale dist/), with cluster/ and vendor/ beside it as the build places them.
"""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright
from starlette.applications import Starlette
from starlette.responses import FileResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[2]
SHOTS = ROOT / "var" / "screens" / "design"
REFERENCE = Path(__file__).resolve().parent / "screens"
SIZES = {"phone": (390, 844), "desk": (1440, 900)}
BUDGET = 600 * 1024
PAGES = {
    "home": ("/", "Demo farm for the Tatweer Hackathon"),
    "twin": ("/twin/", "Demo farm for the Tatweer Hackathon"),
    "card-en": ("/card/F-00?lang=en&date=2026-12-10", "not a salt measurement"),
    "card-ar": ("/card/F-00?lang=ar&date=2026-12-10", "Machine translated, not yet checked by a native speaker"),
    "talk": ("/talk", "not a salt measurement"),
    "map": ("/map/", "not a salt measurement"),
}
# Controls a thumb has to hit. Links inside running text are exempt, as in any document.
CONTROLS = "button, [role=radio], .routes a, .langs a, .controls button, .home, .lockup"


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def base():
    before = os.environ.get("OFFLINE")
    os.environ["OFFLINE"] = "1"  # the card reads the weather fixture, never the network
    from server.app import TextGZip, app as saqi

    web = ROOT / "web"
    site = Starlette(routes=[
        Mount("/cluster", StaticFiles(directory=ROOT / "cluster")),
        Mount("/vendor", StaticFiles(directory=ROOT / "vendor")),
        Mount("/brand", StaticFiles(directory=web / "brand")),
        Mount("/art", StaticFiles(directory=web / "art")),
        Mount("/s", StaticFiles(directory=web / "s")),
        Mount("/story", StaticFiles(directory=web / "story")),
        Mount("/map", StaticFiles(directory=web / "map", html=True)),
        Mount("/twin", StaticFiles(directory=web / "twin", html=True)),
        Route("/", lambda request: FileResponse(web / "index.html")),
        Mount("/", app=saqi),
    ])
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(TextGZip(site), host="127.0.0.1", port=port, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5)
    if before is None:
        os.environ.pop("OFFLINE", None)
    else:
        os.environ["OFFLINE"] = before


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chromium")
        yield b
        b.close()


def compare(shot: Path, name: str) -> str | None:
    """None when the screenshot matches its reference (or no comparison applies here), else what differs."""
    ref = REFERENCE / name
    small = Image.open(shot).convert("RGB")
    small = small.resize((small.width // 2, small.height // 2))
    if os.environ.get("SAQI_UPDATE_SCREENS") == "1":
        REFERENCE.mkdir(exist_ok=True)
        small.save(ref, optimize=True)
        return None
    if sys.platform != "darwin" or not ref.is_file():
        return None
    want = Image.open(ref).convert("RGB")
    if abs(want.height - small.height) > 4 or want.width != small.width:
        return f"{name}: size {small.size} against reference {want.size}"
    h = min(want.height, small.height)
    diff = ImageChops.difference(want.crop((0, 0, want.width, h)), small.crop((0, 0, small.width, h))).convert("L")
    changed = sum(diff.point(lambda v: 255 if v > 48 else 0).histogram()[255:]) / (want.width * h)
    return f"{name}: {changed:.1%} of the page changed" if changed > 0.02 else None


@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("name", PAGES)
def test_page_meets_the_design_rules(base, browser, name, size):
    path, must_say = PAGES[name]
    width, height = SIZES[size]
    ctx = browser.new_context(viewport={"width": width, "height": height}, reduced_motion="reduce",
                              is_mobile=size == "phone", has_touch=size == "phone")
    page = ctx.new_page()
    done, errors = [], []
    page.on("requestfinished", lambda r: done.append(r))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(base + path, wait_until="networkidle")
    page.evaluate("document.fonts.ready")
    # scroll through once, as a visitor would, so the lazy pictures below the first screen load
    page.evaluate("""async () => { for (let y = 0; y < document.body.scrollHeight; y += 400) {
        window.scrollTo(0, y); await new Promise(r => setTimeout(r, 40)); } window.scrollTo(0, 0); }""")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)

    assert errors == [], errors
    assert must_say in " ".join(page.content().split())  # as read: line breaks in the source are spaces
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "sideways scroll"

    small = page.evaluate(f"""() => [...document.querySelectorAll({CONTROLS!r})]
        .filter(e => e.offsetParent !== null)
        .map(e => [e.id || e.className || e.tagName, e.getBoundingClientRect().height])
        .filter(([, h]) => h < 44)""")
    assert small == [], f"controls under 44 px: {small}"

    pictures = page.evaluate("""() => [...document.images].map(i => ({src: i.getAttribute('src'),
        w: i.getAttribute('width'), h: i.getAttribute('height'), alt: i.getAttribute('alt')}))""")
    for p in pictures:
        assert p["w"] and p["h"] and p["alt"] is not None, p
        assert p["src"].endswith((".svg", ".webp")), f"pictures are SVG or WebP: {p['src']}"

    wire = sum(r.sizes()["responseBodySize"] + r.sizes()["responseHeadersSize"] for r in done
               if "/cluster/background-" not in r.url)
    assert wire < BUDGET, f"{name}: {wire // 1024} KB on the wire"

    SHOTS.mkdir(parents=True, exist_ok=True)
    shot = SHOTS / f"{name}-{size}.png"
    page.screenshot(path=str(shot), full_page=True)
    ctx.close()
    problem = compare(shot, f"{name}-{size}.png")
    assert problem is None, problem


def test_the_logo_sounds_wait_for_a_tap(base, browser):
    """The home page never fetches a sound on its own; one tap on Play with sound fetches all four."""
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    asked = []
    page.on("request", lambda r: asked.append(r.url))
    page.goto(base + "/", wait_until="load")  # the film plays and streams, so the network is never idle
    page.wait_for_timeout(2500)
    assert not [u for u in asked if u.endswith(".mp3")]
    page.click("[data-test=logo-sound]")
    page.wait_for_timeout(1500)
    assert len([u for u in asked if u.endswith(".mp3")]) == 4
    ctx.close()


def test_the_voice_library_loads_only_when_reached_for(base, browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    page = ctx.new_page()
    asked = []
    page.on("request", lambda r: asked.append(r.url))
    page.goto(base + "/talk", wait_until="networkidle")
    assert not [u for u in asked if "elevenlabs-client" in u]
    page.hover("#talk")
    page.wait_for_timeout(800)
    assert [u for u in asked if "elevenlabs-client" in u]
    ctx.close()
