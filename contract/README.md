# contract/

Lane 1. The checker for the frozen data contract (`docs/CONTRACT.md`, version 1).

Run: `uv run python contract/check.py data/` (add `--part` for a folder that is part of a bundle). It checks: a boolean top-level `fixture` in every file and all files agreeing; `meta.json` with `contract_version` "1" and `product` "saqi"; every number object (kind, source, assumption when simulated, `why_missing` when null); every series (equal lengths, kind, unit, source, a reason for each null year); the top-level keys of each known file. It ends `CONTRACT OK: <n> files, fixture=<true|false>` or prints `CONTRACT FAIL:` lines and exits 1.
