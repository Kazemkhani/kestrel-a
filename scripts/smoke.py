"""G6 smoke: open every route of the local server in a real browser, at two sizes.

Starts the server with OFFLINE=1 on a free port, opens every route in scripts/routes.txt at
1280x720 and 390x844, and fails on any console error, any failed request or any request to
an outside address (which is blocked). On HTML pages it checks that the demo farm's one footer line
("Demo farm for the Tatweer Hackathon...") is visible when data/meta.json says "fixture": true and absent when it
says false
(or, for a page with <meta name="saqi-bundle">, when the bundle it names says so).
Screenshots go to var/screens/ (gitignored) for a person to open.

Prints "SMOKE OK: <routes> routes at 2 sizes" or "SMOKE FAIL: ..." lines and exits 1.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
SIZES = [(1280, 720), (390, 844)]
# The demo farm says so in one small footer line, not a banner (Amir, 16 December 2026).
BAND = "Demo farm for the Tatweer Hackathon"



def film_range(request) -> bool:
    """True for a cancelled range of the home page's film: how a browser streams video, never an error."""
    return request.url.endswith(".mp4") and "ERR_ABORTED" in (request.failure or "")

def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def wait_up(base: str, proc: subprocess.Popen) -> bool:
    for _ in range(100):
        if proc.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(base + "/healthz", timeout=1) as r:
                if r.status == 200:
                    return True
        except OSError:
            time.sleep(0.2)
    return False


def bundle_fixture(page, default: bool) -> bool:
    """A page that reads another bundle than data/ names its meta.json in <meta name="saqi-bundle">;
    the band rule then follows that bundle's fixture flag (for example /map/ reads cluster/, fixture false)."""
    ref = page.locator('meta[name="saqi-bundle"]')
    if ref.count() == 0:
        return default
    path = ROOT / ref.first.get_attribute("content").lstrip("/").replace("/", os.sep)
    return json.loads(path.read_text(encoding="utf-8")).get("fixture") is True


def main() -> int:
    routes = [r.strip() for r in (ROOT / "scripts" / "routes.txt").read_text().splitlines()
              if r.strip() and not r.startswith("#")]
    fixture = json.loads((ROOT / "data" / "meta.json").read_text(encoding="utf-8")).get("fixture") is True
    shots = ROOT / "var" / "screens"
    shots.mkdir(parents=True, exist_ok=True)
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    env = dict(os.environ, OFFLINE="1")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "server.app:app", "--host", "127.0.0.1",
                             "--port", str(port)], cwd=ROOT, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    fails: list[str] = []
    notes: list[str] = []
    try:
        if not wait_up(base, proc):
            print("SMOKE FAIL: the local server did not start")
            return 1
        with sync_playwright() as pw:
            # Full Chromium in new headless mode: the headless shell cannot take screenshots on this Mac.
            browser = pw.chromium.launch(channel="chromium")
            for w, h in SIZES:
                ctx = browser.new_context(viewport={"width": w, "height": h})
                ctx.route("**/*", lambda route: route.continue_() if route.request.url.startswith(base)
                          else route.abort())
                for route in routes:
                    page = ctx.new_page()
                    problems: list[str] = []
                    page.on("console", lambda m, p=problems: p.append(f"console {m.type}: {m.text}")
                            if m.type == "error" else None)
                    # The home page's film streams in ranges: the browser cancels a range it no longer needs
                    # (net::ERR_ABORTED). That is how video plays, not a failure.
                    page.on("requestfailed", lambda r, p=problems: None if film_range(r) else
                            p.append(f"request failed: {r.url}"))
                    page.on("response", lambda r, p=problems: p.append(f"HTTP {r.status}: {r.url}")
                            if r.status >= 400 else None)
                    # A playing film keeps a request open, so the network is never idle: wait for load, then
                    # give the page's own late scripts time to run.
                    resp = page.goto(base + route, wait_until="load")
                    page.wait_for_timeout(2500)
                    ctype = (resp.headers.get("content-type", "") if resp else "")
                    if "text/html" in ctype:
                        band = page.get_by_text(BAND, exact=False)
                        page_fixture = bundle_fixture(page, fixture)
                        if page_fixture and not (band.count() > 0 and band.first.is_visible()):
                            problems.append("demo farm line not visible on a fixture bundle")
                        if not page_fixture and band.count() > 0:
                            problems.append("demo farm line shown on a real bundle")
                    name = (route.strip("/").replace("/", "_") or "root") + f"-{w}x{h}.png"
                    # Screenshots are for a person to look at, not a pass condition. Chromium on this Mac
                    # sometimes refuses one, so try three times and say so if none is saved.
                    for attempt in range(3):
                        try:
                            page.wait_for_timeout(200 * attempt)
                            page.screenshot(path=str(shots / name), full_page=True)
                            break
                        except Exception as exc:  # noqa: BLE001
                            last = exc
                    else:
                        notes.append(f"SMOKE NOTE: no screenshot saved for {route} at {w}x{h} ({type(last).__name__})")
                    fails.extend(f"{route} at {w}x{h}: {p}" for p in problems)
                    page.close()
                ctx.close()
            browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=10)
    for n in notes:
        print(n)
    for f in fails:
        print(f"SMOKE FAIL: {f}")
    if fails:
        return 1
    print(f"SMOKE OK: {len(routes)} routes at 2 sizes, screenshots in var/screens/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
