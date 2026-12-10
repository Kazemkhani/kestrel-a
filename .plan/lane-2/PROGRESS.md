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

## Liwa farm map, Mezaira'a cluster (WP-06 cells and labels, WP-07 desk backtest v1), 2026-12-10 06:58 UAE, Claude Code (Claude Opus 5.5) for Amir, covering Lane 2

Route: Landsat Collection 2 Level-2 from the Planetary Computer catalogue, anonymously, as in WP-05. Box 53.705 to 53.745 E, 23.086 to 23.119 N (about 4.1 by 3.7 km, 3 km west of Mezaira'a). Plot outlines were not drawn: 90 m cells on the Landsat pixel grid over a Landsat "once had palm cover" mask (docs/METHOD.md#cluster), stated as cells on the map. ESA WorldCover 2021 used as a check only. OpenStreetMap: the public Overpass service refused the query (address banned); not worked around.

Verified (with proof):

- `uv run python -m engine.cluster_scenes` -> SCENES OK: 927 cached, 891 new, 9 unreadable (the 9 are path 160 scenes on another grid, EPSG:32640, refused by design; 2 min 56 s)
- rule written and committed before any cell was labelled: `git log --format="%h %cI %s" -- engine/labels.py` -> 5921cd8 2026-12-10T06:49:08+04:00 (cluster.py first committed at 78c99a8, after it)
- label tests written with the code, not watched failing first: `uv run pytest -q tests/engine/test_labels.py` -> 14 passed
- `uv run python -m engine.cluster` -> CLUSTER OK: 263 cells, 1984 to 2025, labels v1-desk, lost 76, slipping 53; a second run: `git status --porcelain cluster/` -> empty
- `uv run python contract/check.py cluster/` -> CONTRACT OK: 6 files, fixture=false
- the two Check-in 2 plots agree: cells over P-901 lost (C-255 since 2010, C-256 since 2013); cells over P-902 steady (C-261 to C-263)
- `uv run pytest -q` -> 70 passed (includes tests/engine/test_cluster.py summary schema and tests/web/test_map_page.py page build)
- map page opened in Chromium through the local server at 1280x900 and 390x844 with cell C-255 selected, no console error; screenshots var/screens/map/map-desktop.png and map-phone.png read by eye
- `bash scripts/gates.sh` -> ALL GATES PASS (exit 0; G6 SMOKE: 3 routes at 2 sizes including /map/)

Rejected:

- WorldCover as the cell mask: a 2021 snapshot cannot show plots lost before 2021; kept as a check (61 of 62 cells lost by 2021 are mostly bare in it)
- "bare" as at or below bare sand's 95th percentile alone: lost plots sit a little above dune sand; bare is within one sand step (written in METHOD before labelling)
- other Overpass servers after the refusal (fence 8)

Open:

- no hand check of any cell in imagery and no ground check; no split-half pre-registration (WP-07 still to do)
- contract and glossary say steady, slipping, failing, bare; the Check-in 2 plan and this map say steady, slipping, lost. Lane 1 to decide; the checker does not check state words
- Arabic labels not on the map: the glossary has no Arabic word for "lost", and nothing was checked by a native speaker
- cells are about 7 px wide on a 390 px phone: hard to tap; a zoom is needed before field use
- the map is not in the offline file (web/offline-manifest.json belongs to Lane 3)
- Lane 1 files edited for the map: scripts/gates.sh (G2 also checks cluster/), scripts/build.py (copies cluster/), scripts/smoke.py (a page may name its bundle), scripts/routes.txt (/map/), docs/SOURCES.md (WorldCover and OpenStreetMap rows), docs/LANES.md (cluster/ and docs/BACKTEST.md under Lane 2)
- the Planetary Computer terms page is still UNVERIFIED (JavaScript only)
- at the start of the session main had three uncommitted table-padding changes (prettier); stashed on main as "prettier table padding noise found at start of lane-2 map session", not dropped

Commits: 5921cd8..0c1bdbe (and this closeout)
Hand-off: 2026-12-10 TO LANE 1 AND LANE 3: cluster/ is a real bundle (fixture=false), 263 cells, labels v1-desk; map at /map/ after `uv run python scripts/build.py`. Desk backtest in docs/BACKTEST.md: caught 57 of 76 lost, median lead 5 years (stricter 3), 19 missed, 44 false alarms of 115 steady.
For Amir: decide "lost" versus the contract's "bare"/"failing" words; the tripwire reading is in docs/BACKTEST.md (stricter median lead 3 years, one loss in four missed: present the card as history plus "a fall under way", not early warning).

## The morning line, farm profiles, voice and farm card (WP-08, with WP-09 and WP-10 parts), 2026-12-10 08:30 UAE, Claude Code (Claude Opus 5.5) for Amir, covering Lane 2 with Lane 1 and Lane 3 files

Worked in its own git worktree (`../saqi-morning-line`, branch `wp/morning-line`) because the main checkout was in use by the voice-agent session.

Verified (with proof):

- constants read at source on 10 Dec: FAO-56 Table 12 (date palms Kc mid 0.95, height 8 m), equations 47 and 62; FAO-29 Table 1, Table 4 (date palm ECe 4.0, ECw 2.7 at 100%; ECw 21 at 0%), equations (7) and (9), timing of leachings; Open-Meteo daily `et0_fao_evapotranspiration` (mm). `python -m engine.morning --check-constants` -> CONSTANTS: 22 checked at source, 0 null
- `OFFLINE=1 python -m engine.morning --farm F-00 --date 2026-12-10` -> MORNING F-00 2026-12-10 status=advice run=L1:185,L2:180 flush=friday:L1:290,L2:280 (worked by hand in docs/MORNING-EXAMPLES.md)
- `GET /api/morning-line?farm=F-00&lang=ur` answers 200 with minutes per line, flush day, inputs, working, safety, sources and the spoken line; first committed at b67a3c4 for the voice-agent session
- access: stand-ins public; real farms by header token or owner session cookie from a single-use link; same 404 for unknown and unauthorised; tests in tests/console/test_farm_access.py
- ElevenLabs eleven_v4: five clips for F-00 on 10 Dec, 1,075 characters; Scribe read every number back correctly in all five; Bengali "flush" heard as "flash" (known from VOICES.md)
- farm card opened and read by eye: var/screens/card/card-{en,ar}-{phone,desktop}.png, no sideways scroll at 390 px, no console error; printed PDFs are one A4 page each
- `bash scripts/gates.sh` -> ALL GATES PASS (153 tests)

Open:

- every non-English template and the Arabic card strings are machine translated: a native speaker of Urdu, Bengali, Malayalam and Arabic must check them before any worker or owner hears or reads them
- the ECe choice (100% yield, 4.0 dS/m) makes the flush large and refuses water at 10 dS/m or above; a person should decide whether that stays (METHOD#morning, "Choices a person should look at")
- the spoken line with two lines of different minutes runs about 25 seconds, longer than the 15 seconds planned
- no real farm yet: the private registry folder `private/farms/` is empty on this machine
