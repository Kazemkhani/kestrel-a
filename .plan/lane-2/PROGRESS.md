# Lane 2 progress

## WP-01 part B stand-in bundle, 2026-12-09 07:17 UAE, Claude Code (Claude Opus 5.5) for Amir, covering Lane 2

Verified (with proof):

- stand-in tests watched failing first (collection error, no generator), then: `uv run pytest -q` -> 21 passed in 0.37s
- `uv run python -m engine.standin --out fixtures/bundle --install` -> INSTALLED into data/ / STANDIN OK: 9 files in fixtures/bundle
- `uv run python contract/check.py fixtures/bundle/` -> CONTRACT OK: 8 files, fixture=true
- `uv run python contract/check.py data/` -> CONTRACT OK: 8 files, fixture=true
- two runs into two scratch folders, `diff -r` -> IDENTICAL
- awkward cases present (checked by `tests/engine/test_standin.py::test_awkward_cases_exist`): F-00 morning file is keep_usual with null inputs and why_missing; X-03 labelled not_enough_data; X-04 labelled failing while its later years recover; X-01 has one null year with a reason
- scripts/gates.sh: does not exist yet (WP-03)

Rejected:

- none

Open:

- the stand-in morning file has no advice by design: no coefficient may be typed before WP-08 reads each at its FAO source

Commits: 73302d1
Hand-off: 2026-12-09 07:17 TO LANE 3: stand-in bundle in data/ at 73302d1 (fixture=true, farm F-00). Build the farm card against it (WP-10).
For Amir: nothing

## WP-05 Check-in 2 first work (one plot that went bare, one neighbour), 2026-12-09 07:44 UAE, Claude Code (Claude Opus 5.5) for Amir, covering Lane 2

Route: Earth Engine not used. None of the account's 12 Cloud projects has the Earth Engine API on (`gcloud services list --enabled` per project, read-only), and registering one was not allowed in this session. Fallback: Landsat Collection 2 Level-2 (USGS) read anonymously from the Microsoft Planetary Computer STAC catalogue; no account created. Licence: USGS data in the public domain, credit requested ("Landsat-N image courtesy of the U.S. Geological Survey", https://www.usgs.gov/centers/eros/data-citation, read 2026-12-09). Planetary Computer's own terms page needs JavaScript and was not read: UNVERIFIED, recorded in docs/SOURCES.md.

The pair: P-901 (went bare) polygon 53.7330 to 53.7355 E, 23.0929 to 23.0937 N; P-902 (neighbour) 53.7311 to 53.7325 E, 23.0906 to 23.0916 N; a cluster about 3 km west of Mezaira'a. Picked on Landsat true-colour and NDVI-change views of 27 Jan 2000 (Landsat 5) and 20 Mar 2025 (Landsat 8) made by engine/pick_view.py, then checked on the 2001 and 2025 images with outlines. Why in engine/plots_checkin2.geojson. No owner recorded or guessed.

Verified (with proof):

- method and constants written and committed before any series was computed: 9ffe0be (docs/METHOD.md#vigour, engine/landsat_c2l2.json, each constant with its URL and date read)
- vigour tests watched failing first (collection error, no module), then `uv run pytest -q tests/engine` -> 14 passed in 0.18s (run as `.venv/bin/python -m pytest`, see Open)
- `uv run python -m engine.checkin2_pair` -> P-901: 40 years, 2 null, first 1986, last 2025 / P-902: 39 years, 3 null, first 1986, last 2025 / PAIR OK: P-901 40 years, P-902 39 years (936 scenes read, 0 unreadable)
- `pair.json` -> fixture False; `contract/check.py docs/checkin2/ --part` -> CONTRACT OK: 2 files, fixture=false
- `ls docs/checkin2/*.png | wc -l` -> 4 (largest 11.6 KB; scenes.json 195 KB; nothing over 1 MB)
- `grep -c "not a salt measurement" docs/checkin2/README.md` -> 1; `grep -Ei "abandon|salinity map|we know why"` -> no output
- chart and all four images opened and read by eye (chart rendered to PNG through Chromium)
- `bash scripts/gates.sh` -> ALL GATES PASS, exit 0
- `git status --porcelain` -> empty

Rejected:

- Earth Engine route (see above)
- annual medians are lower than single winter scenes (P-901 in Jan 2000 read 0.44; its 2000 median is 0.18): the rule is all twelve months as written before the run; not changed after seeing results

Open:

- the neighbour dipped after 2002 and has risen since 2012; the README says "kept its palms", not "healthy"
- no cross-sensor adjustment: the bare-sand level reads about 0.085 on Landsat 5 and about 0.11 on Landsat 8 and 9 (see the chart); flagged in METHOD
- the GitHub page has not been opened in a browser: the repository is private and main is not on GitHub yet
- uv's shared cache (on the Archive drive) hung at 07:26; commands ran with `.venv/bin/python`, and `uv add rasterio numpy` ran with UV_CACHE_DIR in the session scratchpad. No global config changed

Commits: 9ffe0be..c5dadbf (Lane 2 files: 9ffe0be, 6b862c7, c5dadbf)
Hand-off: 2026-12-09 07:44 TO LANE 1: WP-05 done at c5dadbf. Track 1 first-work link: https://github.com/Kazemkhani/saqi/blob/main/docs/checkin2/README.md (opens once main is on GitHub and the repository is public). engine/vigour.py is ready for WP-06. Credit lines: read (USGS); Planetary Computer terms UNVERIFIED.
For Amir: make the repository public and send main to GitHub before submitting; then open the link on a phone in a private window.
