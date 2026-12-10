# Lane 3 progress

## Polish pass before Milestone 3, 2026-12-10 UAE, Claude Code (Claude Opus 5.5) for Amir

Worked in its own git worktree (`../saqi-polish`, branch `wp/polish` from `origin/dev`).

Verified (with proof):

- 4a2199c: every 404 outside `/api/` is one calm branded page (`server/not_found.html`, English and Arabic), the same bytes for an unknown farm, a real farm without its key, a spent code and a missing page; `/api/*` keeps JSON. Test: tests/console/test_farm_access.py::test_card_404_is_one_calm_page_for_every_id_and_the_api_keeps_json
- 6ba0682: `outputs.run_minutes` and `outputs.flush_minutes` are the longest line's minutes, with its `line_id`, never null on an advice day (calculator version unchanged, the field is filled, not removed); the voice tool and the card still read per-line values. Tests in tests/console/test_morning_api.py
- 666f866: the Arabic card's banner, translation label and footer read right to left, with the English line on its own line below; the stand-in band is Deep Palm with Paper text on every page (it was a red outside the brand kit)
- ae7ce5a and the stroke fix: the map zooms (pinch, buttons, ctrl and wheel), a tap picks the nearest cell within about 28 px with a selection ring, and `/map/#C-143` opens zoomed on that cell. Tests: tests/web/test_map_phone.py (Chromium at 390 x 844 with touch)
- d6303cf: brand pass on `/map/` and `/talk` (the kit's lockup linking home, Noto Sans served locally, Paper sections instead of white boxes, square legend swatches, no dashed boxes); behaviour unchanged
- e020f32: home page at `/` with two sentences in English and Arabic, links to the map, the demo card, Talk to Saqi and the GitHub repository, and the prototype line
- `bash scripts/gates.sh` -> ALL GATES PASS (194 tests); screenshots of every page at phone and desktop size were opened and read by eye

Open:

- the Arabic on the home and 404 pages is machine written, like the card: a native speaker should check it
- the GitHub repository is private, so the home page's code link answers 404 for the public until Amir makes it public
- not deployed: deploy needs Amir's go-ahead
