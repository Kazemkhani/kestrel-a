# engine

Lane 2 (data and evidence). Vigour series, labels, backtest, morning-line calculator, evidence card, stand-in generator.

## The water ledger (`ledger.py`)

How much water each line was given, and when, kept for later reference: one entry per run of one line on one day.

```
uv run python -m engine.ledger add --farm F-01 --date 2026-12-14 --line L1 --minutes 120 --by young_recorder
uv run python -m engine.ledger show --farm F-01 --by week          # or day, month; --from, --to, --json
uv run python -m engine.ledger show --farm F-01 --csv water.csv     # every entry, for a spreadsheet
```

- **Litres** are minutes x the line's flow per palm (its bucket test, the same average as the morning line) x palms, or the reading of a water meter (`--how meter --meter-litres N`).
- **Advised** is what Saqi said for that line that day, flush included on the flush day: from the morning line saved that day (`python -m engine.morning --farm F-01 --write`), else from the calculator, which can answer only while the forecast covers the day. Run `--write` each morning so yesterday's advice is on record.
- **Kept as it was:** palms, flow, litres and advice are written on the entry, so a later bucket test never rewrites the past.
- **Append-only:** a mistake is fixed with `--corrects <entry_id>`; the old entry leaves every total and both stay in the file.
- **Who recorded it, by role only:** `owner`, `worker`, `team` or `young_recorder`. A young recorder is a young person of the farm's family or a local student who times each run with a phone and writes it down, on the weekly sheet in `proof/WATER-LOG.md`. No name, age, phone number or school is ever written.
- **Where:** real farms in `private/ledger/<farm>.jsonl`, the stand-in in `var/ledger/`; neither is committed. `SAQI_LEDGER_DIR` overrides both.
