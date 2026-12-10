"""G5 build: the site folder and the single network-off file.

Copies web/ (as the site root), data/, cluster/ (the real Mezaira'a cluster bundle), vendor/, console/ and room/ into a fresh dist/site/, writes
dist/site/version.json (commit, built_at in UAE time, fixture from data/meta.json), and
writes the single offline file dist/saqi-offline.html.

The offline file inlines every asset listed in web/offline-manifest.json (owned by Lane 3)
into one page, as a map the web code reads instead of fetching (see scripts/README.md).
Until that manifest exists it writes a minimal page with the stand-in band and says so.
If web/index.html does not exist yet, dist/site/index.html is a minimal placeholder page.

Prints "BUILD OK <bytes>" on its last line, <bytes> being the size of the offline file.
"""

from __future__ import annotations

import base64
import html
import json
import mimetypes
import shutil
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
SITE = DIST / "site"
OFFLINE = DIST / "saqi-offline.html"
COPY = ("web", "data", "cluster", "vendor", "console", "room")
UAE = timezone(timedelta(hours=4))
BAND = "STAND-IN DATA, NOT A RESULT"
FOOTER = ("Student prototype for the Tatweer Hackathon, Edition 2. "
          "Not a service of any government body, the festival or the sponsor.")


def commit() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                              text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return "unknown"


def fixture_flag() -> bool:
    meta = ROOT / "data" / "meta.json"
    return bool(json.loads(meta.read_text(encoding="utf-8")).get("fixture")) if meta.is_file() else True


def page(title: str, body: str, fixture: bool, extra_head: str = "") -> str:
    band = (f'<div data-test="standin-band" style="background:#7a1f1f;color:#fff;font:700 16px/1.4 sans-serif;'
            f'padding:8px 12px;min-height:16px">{BAND}</div>') if fixture else ""
    return ("<!doctype html>\n<html lang=\"en\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            f"<link rel=\"icon\" href=\"data:,\"><title>{html.escape(title)}</title>{extra_head}</head>"
            f"<body style=\"margin:0;font:16px/1.5 sans-serif\">{band}<main style=\"padding:16px\">{body}</main>"
            f"<footer style=\"padding:16px;font-size:14px\">{FOOTER}</footer></body></html>\n")


def offline_page(fixture: bool) -> tuple[str, str]:
    manifest = ROOT / "web" / "offline-manifest.json"
    if not manifest.is_file():
        body = '<h1 data-test="offline">Saqi</h1><p>Offline build: no pages listed yet</p>'
        return page("Saqi offline", body, fixture), " (offline page: no pages listed yet)"
    spec = json.loads(manifest.read_text(encoding="utf-8"))
    entry = (SITE / spec["entry"]).read_text(encoding="utf-8")
    assets = {}
    for rel in spec.get("assets", []):
        p = SITE / rel
        mime = mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        assets[rel] = f"data:{mime};base64," + base64.b64encode(p.read_bytes()).decode("ascii")
    script = "<script>window.SAQI_ASSETS = " + json.dumps(assets, sort_keys=True) + ";</script>"
    if "</head>" not in entry:
        raise SystemExit(f"BUILD FAIL: {spec['entry']} has no </head> to inline assets before")
    return entry.replace("</head>", script + "</head>", 1), f" (offline page: {len(assets)} assets inlined)"


def main() -> int:
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir(parents=True)
    for name in COPY:
        src = ROOT / name
        if src.is_dir():
            # web/ is the site's root, as the server serves web/ when no build exists.
            dst = SITE if name == "web" else SITE / name
            shutil.copytree(src, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("README.md", "__pycache__"))
    fixture = fixture_flag()
    note = ""
    if not (SITE / "index.html").is_file():
        body = ("<h1 data-test=\"home\">Saqi</h1><p>The morning line for the farm worker and the farm card "
                "for the owner. Pages appear here as each lane builds them.</p>"
                "<p>Saqi advises. The owner decides.</p>")
        (SITE / "index.html").write_text(page("Saqi", body, fixture), encoding="utf-8")
        note = " (placeholder home page: web/index.html not written yet)"
    version = {"commit": commit(), "built_at": datetime.now(UAE).isoformat(timespec="seconds"), "fixture": fixture}
    (SITE / "version.json").write_text(json.dumps(version, indent=2) + "\n", encoding="utf-8")
    text, offline_note = offline_page(fixture)
    OFFLINE.write_text(text, encoding="utf-8")
    size = OFFLINE.stat().st_size
    print(f"site: {SITE.relative_to(ROOT)}{note}")
    print(f"BUILD OK {size}{offline_note}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
