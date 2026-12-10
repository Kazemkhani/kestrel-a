"""The map on a phone: a link opens one cell, a tap picks the nearest cell with a ring, and the map zooms.

Runs the page in Chromium at phone size (390 x 844, touch) against web/ and cluster/ served as plain files (and the
fonts from the card's asset route),
so it tests the page as written, not a stale build.
"""

from __future__ import annotations

import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import sync_playwright
from starlette.applications import Starlette
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

ROOT = Path(__file__).resolve().parents[2]


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def page():
    from server.card import card_asset  # the fonts, as the site serves them

    app = Starlette(routes=[Route("/card/assets/{name}", lambda request: card_asset(request.path_params["name"])),
                            Mount("/cluster", StaticFiles(directory=ROOT / "cluster")),
                            Mount("/vendor", StaticFiles(directory=ROOT / "vendor")),
                            Mount("/", StaticFiles(directory=ROOT / "web", html=True))])
    port = _free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chromium")
        ctx = browser.new_context(viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True)
        pg = ctx.new_page()
        errors: list[str] = []
        pg.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        pg.base = f"http://127.0.0.1:{port}"
        pg.errors = errors
        yield pg
        browser.close()
    server.should_exit = True
    t.join(timeout=5)


def open_map(pg, hash_: str = ""):
    pg.goto("about:blank")  # a fresh load each time, not a same-page hash change
    pg.goto(pg.base + "/map/" + hash_)
    pg.wait_for_selector("#map rect.cell")


def view_width(pg) -> float:
    return float(pg.locator("#map svg").get_attribute("viewBox").split()[2])


def selected(pg) -> str | None:
    loc = pg.locator("#map rect.cell.selected")
    return loc.get_attribute("data-cell") if loc.count() else None


def test_a_link_opens_the_map_on_one_cell(page):
    open_map(page, "#C-143")
    assert selected(page) == "C-143"
    assert page.locator("#cell-title").inner_text().startswith("C-143:")
    assert page.locator("#picked").inner_text().startswith("C-143:")
    assert page.locator("[data-test=selection-ring]").get_attribute("visibility") == "visible"
    assert view_width(page) < 141 / 2, "the link zooms in on the cell"
    open_map(page, "#C-999")  # an unknown id leaves the whole map and no selection
    assert selected(page) is None and view_width(page) == 141
    assert page.errors == []


def test_a_tap_near_a_small_cell_picks_the_nearest_and_rings_it(page):
    open_map(page)
    rect = page.locator('#map rect[data-cell="C-143"]').bounding_box()
    assert rect["width"] < 10, "at the whole-map zoom a cell is a few pixels wide on a phone"
    # tap 9 px off the cell's centre, outside the cell itself
    page.touchscreen.tap(rect["x"] + rect["width"] / 2 + 9, rect["y"] + rect["height"] / 2 + 2)
    picked = selected(page)
    assert picked is not None
    centres = page.evaluate("""() => [...document.querySelectorAll('#map rect.cell')].map(r => {
        const b = r.getBoundingClientRect(); return [r.dataset.cell, b.x + b.width / 2, b.y + b.height / 2]; })""")
    tx, ty = rect["x"] + rect["width"] / 2 + 9, rect["y"] + rect["height"] / 2 + 2
    nearest = min(centres, key=lambda c: (c[1] - tx) ** 2 + (c[2] - ty) ** 2)[0]
    assert picked == nearest
    assert page.url.endswith("#" + picked), "the address can be copied to send the owner to this cell"
    ring = page.locator("[data-test=selection-ring]").bounding_box()
    assert ring["width"] >= 24, "the ring is easy to see at a few pixels per cell"


def test_zoom_buttons_and_pinch(page):
    open_map(page)
    assert view_width(page) == 141
    for name in ("#zoom-in", "#zoom-out", "#zoom-all"):
        assert page.locator(name).bounding_box()["height"] >= 44
    page.click("#zoom-in")
    assert view_width(page) == pytest.approx(70.5)
    page.click("#zoom-out")
    assert view_width(page) == pytest.approx(141)
    # a two-finger pinch, as the browser reports it in pointer events
    page.evaluate("""() => {
        const svg = document.querySelector('#map svg'); const b = svg.getBoundingClientRect();
        const cx = b.x + b.width / 2, cy = b.y + b.height / 2;
        const ev = (type, id, x, y) => svg.dispatchEvent(new PointerEvent(type, {pointerId: id, clientX: x, clientY: y,
            pointerType: 'touch', isPrimary: id === 1, bubbles: true}));
        ev('pointerdown', 1, cx - 20, cy); ev('pointerdown', 2, cx + 20, cy);
        ev('pointermove', 2, cx + 60, cy); ev('pointermove', 1, cx - 60, cy);
        ev('pointerup', 1, cx - 60, cy); ev('pointerup', 2, cx + 60, cy);
    }""")
    assert view_width(page) < 141 / 2, "spreading two fingers zooms in"
    assert selected(page) is None, "a pinch never picks a cell"
    page.click("#zoom-all")
    assert view_width(page) == 141
