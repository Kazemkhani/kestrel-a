# Lane 2 task

## Liwa farm map for the Mezaira'a cluster (WP-06 cells and labels, WP-07 desk backtest first version), 10 December 2026

Done by an AI session (Claude Opus 5.5) for Amir, covering Lane 2 and the small Lane 1 and Lane 3 edits the map page needed. Promised in the Check-in 2 plan for 15 December.

Goal: cells for a few square kilometres around Mezaira'a, a forty-year vigour series and a steady / slipping / lost label for each, a contract-style summary, a map page at /map/, and a first desk backtest.

Acceptance checks:

- `uv run python -m engine.cluster_scenes`: SCENES OK
- `uv run python -m engine.cluster`: CLUSTER OK; a second run changes nothing in cluster/
- `uv run python contract/check.py cluster/`: CONTRACT OK, fixture=false
- `uv run pytest -q`: all passed (label rule on invented series, summary schema, page build)
- the map page opened in a browser and read by eye at 1280 and 390 wide
- `bash scripts/gates.sh`: ALL GATES PASS
- docs/METHOD.md#cluster and #labels committed before any cell label was computed

Steps:

- [x] Cache every Landsat scene over the box (engine/cluster_scenes.py)
- [x] Reference sand; label rule written in METHOD and tested on invented series; commit before labelling
- [x] Cells, series, labels, WorldCover check, bundle (engine/cluster.py)
- [x] Map page, tests, gates
- [x] docs/BACKTEST.md, closeout, push to dev
