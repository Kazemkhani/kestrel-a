# Lane 1 task

## WP-01 part A: Saqi scaffold, contract v1 frozen, checker, minimal server

Goal: create the `saqi` repository with every folder, the frozen data contract version 1, the contract checker and a minimal server, so every lane can build on Thursday 10 December against files with the real shape.

Acceptance checks (from the brief):

- `cd <repo> && pwd`: the saqi clone
- `uv run pytest -q`: N passed
- `uv run python contract/check.py fixtures/bundle/`: CONTRACT OK, fixture=true (after part B)
- `uv run python contract/check.py data/`: CONTRACT OK, fixture=true (after part B)
- stand-in twice, `diff -r`: IDENTICAL (after part B)
- `test ! -e .env && grep -c "=" .env.example`: 0
- `git log --format='%an %s' | head -3`: real author, plain messages
- `git status --short`: empty

Steps:

- [ ] Root files: README.md, LICENSE-PENDING.md (D-05 unanswered), .gitignore, .env.example, pyproject.toml, uv.lock
- [ ] docs: STRATEGY, CONTRACT, RULES, LANES, SOURCES, MODELS
- [ ] Folder READMEs, coordination/, .plan/
- [ ] tests/contract/test_check.py first, watch it fail
- [ ] contract/check.py until the tests pass
- [ ] server/app.py, Dockerfile, README, health test
- [ ] Commit "Saqi scaffold, contract v1 frozen, checker"
