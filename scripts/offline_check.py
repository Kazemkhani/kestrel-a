"""G7 network-off: the single offline file must work with no network at all.

Opens dist/saqi-offline.html from disk with every request that is not file:, data: or blob:
aborted, and fails on any console error, any blocked request, or any selector in
scripts/offline_selectors.txt that is missing from the page.

Prints "OFFLINE OK: <n> selectors found" or "OFFLINE FAIL: ..." lines and exits 1.
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
FILE = ROOT / "dist" / "saqi-offline.html"
LOCAL = ("file:", "data:", "blob:")


def main() -> int:
    if not FILE.is_file():
        print("OFFLINE FAIL: dist/saqi-offline.html missing; run scripts/build.py first")
        return 1
    selectors = [s.strip() for s in (ROOT / "scripts" / "offline_selectors.txt").read_text().splitlines()
                 if s.strip() and not s.startswith("#")]
    fails: list[str] = []
    with sync_playwright() as pw:
        # Full Chromium in new headless mode, as in smoke.py.
        browser = pw.chromium.launch(channel="chromium")
        ctx = browser.new_context(viewport={"width": 390, "height": 844})

        def gate(route):
            if route.request.url.startswith(LOCAL):
                route.continue_()
            else:
                fails.append(f"blocked request to {route.request.url}")
                route.abort()

        ctx.route("**/*", gate)
        page = ctx.new_page()
        page.on("console", lambda m: fails.append(f"console {m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: fails.append(f"page error: {e}"))
        page.goto(FILE.as_uri(), wait_until="load")
        page.wait_for_timeout(500)
        for sel in selectors:
            if page.locator(sel).count() == 0:
                fails.append(f"selector missing: {sel}")
        browser.close()
    for f in fails:
        print(f"OFFLINE FAIL: {f}")
    if fails:
        return 1
    print(f"OFFLINE OK: {len(selectors)} selectors found, no request left the machine")
    return 0


if __name__ == "__main__":
    sys.exit(main())
