# Lane 2 task

## WP-05 Check-in 2 first work: one plot that went bare, one healthy neighbour

Done by the Lane 1 session (Amir's account) on 9 December 2026, because Lane 2 had not started yet.

Goal: a forty-year palm vigour chart and before and after images for one plot near Mezaira'a that was green and went bare, and one healthy neighbour, with a plain-words page at `docs/checkin2/README.md`.

Route: Earth Engine needs a registered Cloud project; none of the account's projects has the Earth Engine API on, and this session may not register or create one. So the brief's fallback applies, through an open archive that needs no account: Landsat Collection 2 Level 2 read from the Microsoft Planetary Computer's public STAC catalogue (anonymous access). The Earth Engine version waits for a registered project.

Acceptance checks (from the brief):

- `uv run pytest -q tests/engine`: n passed
- `uv run python -m engine.checkin2_pair`: PAIR OK: P-901 <n> years, P-902 <n> years
- `pair.json` fixture False
- `ls docs/checkin2/*.png | wc -l`: 4
- "not a salt measurement" in the README: 1 or more
- no "abandon", "salinity map", "we know why" in the README
- `bash scripts/gates.sh`: ALL GATES PASS
- `git status --porcelain`: empty

Steps:

- [ ] Read the sources (collection metadata, USGS product and data policy pages); write `docs/METHOD.md#vigour` with the composite rule before computing; commit
- [ ] Tests first in `tests/engine/test_vigour.py`; `engine/vigour.py` until green; commit (unit 1)
- [ ] Pick the pair from imagery; `engine/plots_checkin2.geojson`
- [ ] `engine/checkin2_pair.py`: series, `pair.json`, chart, four images
- [ ] README, credits, gates green; commit (unit 2)
