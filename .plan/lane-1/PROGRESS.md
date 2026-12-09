# Lane 1 progress

## WP-01 part A Saqi scaffold and contract v1, 2026-12-09 07:17 UAE, Claude Code (Claude Opus 5.5) for Amir

Verified (with proof):

- the saqi clone: `pwd` -> /Users/amirclaw/work/tatweer-build/saqi
- tests: `uv run pytest -q` -> 21 passed in 0.37s (14 contract checker tests, 1 server health test, 6 stand-in tests)
- contract tests watched failing first against an empty checker: `uv run pytest -q tests/contract` -> 13 failed, 1 passed; then 14 passed with the real checker
- `uv run python contract/check.py fixtures/bundle/` -> CONTRACT OK: 8 files, fixture=true
- `uv run python contract/check.py data/` -> CONTRACT OK: 8 files, fixture=true
- `.env.example` names only: `test ! -e .env && grep -c "=" .env.example` -> 0
- `git log --format='%an %s' | head -3` -> Kazemkhani Stand-in bundle from engine.standin on invented inputs / Kazemkhani Saqi scaffold, contract v1 frozen, checker
- `git status --short` -> empty
- scripts/gates.sh: does not exist yet (WP-03)

Rejected:

- none

Open:

- D-03 lane names and D-05 licence not answered: defaults used, `LICENSE-PENDING.md` written instead of `LICENSE`
- `server/Dockerfile` written but not built (no docker build in this session; deploy is WP-04)
- not on GitHub yet: the machine's hook blocks sending commits to the protected branch without a session nonce from Amir (see FINDINGS)

Commits: c179fa4..73302d1
Hand-off: 2026-12-09 07:17 TO ALL: WP-01 done at 73302d1. saqi scaffold and contract v1 frozen; checker prints CONTRACT OK. Read docs/CONTRACT.md before writing any JSON. Lane 2: stand-in bundle next.
For Amir: answer D-03 (lane names) and D-05 (licence; MIT recommended).

## WP-03 Gates script and guard (saqi side, units 1 and 2), 2026-12-09 07:24 UAE, Claude Code (Claude Opus 5.5) for Amir

Verified (with proof):

- guard tests watched failing first (`uv run pytest -q tests/contract/test_guard.py` -> 13 failed), then 13 passed
- claims tests watched failing first (`uv run pytest -q tests/contract/test_claims.py` -> 5 failed), then 5 passed
- `uv run python scripts/guard.py` -> GUARD OK
- `bash scripts/install-hooks.sh` -> HOOK INSTALLED (the guard then ran inside the next two commits: the hook printed GUARD OK)
- `uv run pytest -q tests/contract` -> 32 passed in 2.62s
- `uv run python scripts/build.py` -> BUILD OK 702 (offline page: no pages listed yet)
- `uv run python scripts/claims.py` -> CLAIMS OK (one review line: "first" in the placeholder docs/checkin2/README.md)
- `bash scripts/gates.sh --fast; echo "exit $?"` -> FAST GATES PASS / exit 0
- `bash scripts/gates.sh; echo "exit $?"` -> G9 NUMBERS: NOT YET ON (WP-22 switches it on) / ALL GATES PASS / exit 0
- a gate can fail: "salinity map" planted in web/temp.html of a scratch clone -> `CLAIMS FAIL: web/temp.html:1: say palm vigour and well reading`, exit 1; scratch clone deleted
- the stand-in band is visible at 390x844: var/screens/root-390x844.png opened and read by eye

Rejected:

- Playwright's headless shell: every screenshot timed out on this Mac; the browser gates use full Chromium in headless mode (`channel="chromium"`), which worked

Open:

- silah side of WP-03: not in this session's scope
- not on GitHub yet: the hook blocks sending commits without Amir's session nonce
- `dist/site/index.html` is a placeholder made by the build until Lane 3 writes `web/index.html`

Commits: 8b27501..ae1d81c
Hand-off: 2026-12-09 07:24 TO ALL: WP-03 done at saqi@ae1d81c (silah not started). Run bash scripts/gates.sh before every commit you share and read the last line. Lanes 3 and 4: list pages in web/offline-manifest.json, mark views with data-test, ask me to add routes and selectors. G9 switches on when Lane 5 creates docs/pitch/ALLOWED-NUMBERS.txt.
For Amir: the hook needs your session nonce before anything reaches GitHub.
