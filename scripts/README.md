# scripts/

Lane 1. The gates, the guard, the build.

## The gates

Run bare and read the last line: `bash scripts/gates.sh` ends `ALL GATES PASS` or `GATES FAILED: <names>`; `bash scripts/gates.sh --fast` runs G1 to G4 and ends `FAST GATES PASS`. A missing script or suite is a FAIL, never a skip. Each gate's output is in `var/gates/<NAME>.log`.

| Gate | Name                                                                                                                                      | Run it alone                                                                       |
| ---- | ----------------------------------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------- |
| G1   | GUARD: no key, phone number, `.env`, `private/` or `var/` file, nothing over 5 MB outside `data/frames/` and `vendor/`                    | `uv run python scripts/guard.py`                                                   |
| G2   | CONTRACT: `data/` and `fixtures/bundle/` follow `docs/CONTRACT.md`                                                                        | `uv run python contract/check.py data/`                                            |
| G3   | UNITS: every test suite                                                                                                                   | `uv run pytest -q`                                                                 |
| G4   | STANDIN: the stand-in regenerates byte for byte                                                                                           | `uv run python -m engine.standin --out <tmp>` then `diff -r <tmp> fixtures/bundle` |
| G5   | BUILD: `dist/site/` and `dist/saqi-offline.html`                                                                                          | `uv run python scripts/build.py`                                                   |
| G6   | SMOKE: every route in `routes.txt` at 1280x720 and 390x844, no console error, no failed request, the stand-in band when `fixture` is true | `uv run python scripts/smoke.py`                                                   |
| G7   | OFFLINE: the offline file with every outside request blocked, every selector in `offline_selectors.txt` present                           | `uv run python scripts/offline_check.py`                                           |
| G8   | CLAIMS: no forbidden sentence from `docs/RULES.md` in `web/`, `docs/pitch/`, `docs/checkin2/`, `README.md`, `console/`, `room/`           | `uv run python scripts/claims.py`                                                  |
| G9   | NUMBERS: every number in `docs/pitch/*.md` comes from the bundle or `docs/pitch/ALLOWED-NUMBERS.txt`; off until WP-22                     | `uv run python scripts/numbers.py`                                                 |

Install the pre-commit guard once per clone: `bash scripts/install-hooks.sh`. Playwright's Chromium is needed once per machine: `uv run playwright install chromium`. The browser gates use full Chromium in headless mode (`channel="chromium"`), because the headless shell could not take screenshots on the team's Mac.

## The offline asset map (for Lanes 3 and 4)

List your pages and assets in `web/offline-manifest.json`: `{"entry": "index.html", "assets": ["data/meta.json", "data/vigour.json"]}`, paths relative to the site root (web/ is the root; data/ is at `data/`). The build inlines each asset into the entry page as `window.SAQI_ASSETS`, a map from path to a `data:` URL. In your page, read an asset from `window.SAQI_ASSETS[path]` when it is present, else fetch it. Mark the main element of each view with a `data-test` attribute and ask Lane 1 to add your routes to `routes.txt` and your selectors to `offline_selectors.txt`.
