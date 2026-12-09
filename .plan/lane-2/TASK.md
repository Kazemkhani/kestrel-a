# Lane 2 task

## WP-01 part B: stand-in bundle from engine.standin on invented inputs

Done by the Lane 1 session (Amir's account) on 9 December 2026, because Lane 2 had not started yet.

Goal: a complete fixture bundle made by a program from invented inputs, byte-identical on every run, passing the contract checker, with awkward cases on purpose.

Acceptance checks (from the brief):

- `uv run pytest -q`: N passed
- `uv run python contract/check.py fixtures/bundle/`: CONTRACT OK, fixture=true
- `uv run python contract/check.py data/`: CONTRACT OK, fixture=true
- two runs into two folders, `diff -r`: IDENTICAL
- `git status --short`: empty

Steps:

- [ ] `fixtures/inputs/`: four invented plots, a recipe per plot for an invented forty-year series, farm F-00 with two lines, bucket test, one well reading
- [ ] `tests/engine/test_standin.py` first: byte-identical runs, checker passes, the awkward cases exist
- [ ] `engine/standin.py` with `--out` and `--install` (never over a real bundle)
- [ ] Generate `fixtures/bundle/` and install into `data/`
- [ ] Commit "Stand-in bundle from engine.standin on invented inputs"
