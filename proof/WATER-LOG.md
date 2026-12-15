# The weekly water log

One sheet per farm per week, kept by the farm's young recorder: a young person of the farm's family, or a local student, who times each run of each line and writes it down. A timed run is more exact than a remembered one, so the ledger is only as good as this sheet.

The young recorder writes no name, no age and no phone number on the sheet. The week starts on Saturday.

**Farm code:** F-____ &nbsp;&nbsp; **Week starting (Saturday):** ____-__-__

| Day | Line | Start time | Stop time | Minutes | Timed or told? | Meter litres (if any) |
|---|---|---|---|---|---|---|
| Sat | L1 | | | | | |
| Sat | L2 | | | | | |
| Sun | L1 | | | | | |
| Sun | L2 | | | | | |
| Mon | L1 | | | | | |
| Mon | L2 | | | | | |
| Tue | L1 | | | | | |
| Tue | L2 | | | | | |
| Wed | L1 | | | | | |
| Wed | L2 | | | | | |
| Thu | L1 | | | | | |
| Thu | L2 | | | | | |
| Fri | L1 | | | | | |
| Fri | L2 | | | | | |

**Entering it:** one line per row, for example

```
uv run python -m engine.ledger add --farm F-01 --date 2026-12-14 --line L1 --minutes 120 --by young_recorder
```

Use `--how reported` for a run someone was told about rather than timed, and `--how meter --meter-litres N` when a meter was read. Then `uv run python -m engine.ledger show --farm F-01 --by week` gives the week's litres against what Saqi advised.
