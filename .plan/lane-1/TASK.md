# Lane 1 task

## WP-03 Gates script and guard (saqi side), units 1 and 2

Goal: one command, `bash scripts/gates.sh`, that runs every check and ends with exactly one line, `ALL GATES PASS` or `GATES FAILED: <names>`, plus a guard that stops a key, a phone number or a private file from being committed.

Amir asked for `bash scripts/gates.sh` ending `ALL GATES PASS` today. The brief's unit 1 ends `FAST GATES PASS` and a missing gate counts as FAIL, so unit 2 (build, smoke, network-off, claims, numbers) is done in `saqi` today as well. Silah is out of scope for this session.

Acceptance checks (from the brief):

- `uv run python scripts/guard.py`: GUARD OK
- `bash scripts/install-hooks.sh`: HOOK INSTALLED
- `uv run pytest -q tests/contract`: N passed
- `uv run python scripts/build.py`: BUILD OK <bytes>
- `uv run python scripts/claims.py`: CLAIMS OK
- `bash scripts/gates.sh --fast; echo "exit $?"`: FAST GATES PASS, exit 0
- `bash scripts/gates.sh; echo "exit $?"`: ALL GATES PASS, exit 0
- a planted "salinity map" in a scratch clone makes `claims.py` print CLAIMS FAIL

Steps:

- [ ] Unit 1: `tests/contract/test_guard.py` first, watch it fail
- [ ] `scripts/guard.py`, `scripts/install-hooks.sh`
- [ ] `scripts/gates.sh` with G1 to G4 and `--fast`; commit "Guard, pre-commit hook and fast gates"
- [ ] Unit 2: `tests/contract/test_claims.py` first; `claims.py`, `numbers.py`, `build.py`, `smoke.py`, `routes.txt`, `offline_check.py`, `offline_selectors.txt`, `scripts/README.md`
- [ ] Extend `gates.sh` to G9; commit "Build, browser gates, claims and numbers stub"
