# Desk backtest, first version: would the slipping flag have warned before a cell was lost?

Run on 10 December 2026 on the Mezaira'a cluster (`cluster/`, built by `uv run python -m engine.cluster`). Rule `v1-desk` (`docs/METHOD.md#labels`), committed at `5921cd8` (2026-12-10 06:49 UAE) before any cell's series or label was computed, and not changed after. Every number below is in `cluster/evidence.json` under `backtest`; per-cell outcomes are under `backtest.per_cell`.

**What this is not.** It is not the pre-registered backtest of WP-07. The rule was not tuned on any outcome, but it was scored on every cell, with no held-out half, and nobody has checked a cell on the ground or by hand in imagery yet. Read it as a first, honest desk check.

## Result

The cluster: 263 cells of 90 m (2.13 square kilometres) where Landsat once saw palm cover, 1986 to 2025. Labels for 2025: 115 steady, 53 slipping, 76 lost, 19 with no label.

| Outcome (rule v1-desk) | Cells | Meaning |
| --- | --- | --- |
| Caught | 57 | Lost, and the slipping flag fired in some year before the lost year |
| Missed | 19 | Lost, and the flag never fired before the lost year |
| Not testable | 0 | Lost, but the year before had no steady or slipping state |
| False alarm | 44 | Steady in 2025, and the flag fired in some year |
| Quiet and steady | 71 | Steady in 2025, the flag never fired |
| Still slipping | 53 | Slipping in 2025: not yet known whether they will be lost |
| No label | 19 | Never clearly above bare sand for three years in a row as a cell |

**Lead time** (lost year minus the first year the flag fired), over the 57 caught cells: median 5 years, range 1 to 31. Counts by lead: 1 year 6, 2 years 9, 3 years 4, 4 years 9, 5 years 9, 7 to 10 years 10, 11 to 17 years 9, 31 years 1.

**A stricter lead**, counted from the start of the last unbroken run of flags that reaches the year before the loss (55 of the 57 caught cells had the flag on in that year): median 3 years, range 1 to 14. Long first-flag leads mostly come from an earlier fall that partly recovered before the final one, so the stricter figure is the fairer reading of "how early".

**Missed:** 19 of 76 lost cells (25%) reached the bare state without the slipping flag firing in any earlier year: their fall was too quick for a rule that averages three years. Their lost years run from 1993 to 2021.

**False alarms:** 44 of the 115 cells steady in 2025 (38%) were flagged slipping at some time and are steady again. Many were flagged for several years (median 6 flagged years; most recent flag between 2001 and 2024). A flag that later clears is not proof the flag was wrong (palms can be replanted or watered again), but on this desk check it is counted against the rule.

## The two simple rules, scored by the same code

| Rule | Caught | Missed | False alarms (of 115 steady) | Median lead (range) |
| --- | --- | --- | --- | --- |
| Slipping, v1-desk | 57 | 19 | 44 | 5 years (1 to 31) |
| Vigour lower than the year before | 75 | 1 | 115 | 15 years (2 to 35) |
| No warning at all | 0 | 76 | 0 | none |

"Lower than the year before" catches almost every loss only because it fires on every cell at some time: all 115 steady cells were flagged. It tells an owner nothing. The slipping rule fires on far fewer steady cells, at the cost of 19 misses.

## A check against an independent map

ESA WorldCover 2021 (10 m, from Sentinel-1 and Sentinel-2) was not used to choose or label any cell. Compared with our 2021 states: 61 of 62 cells lost by 2021 are at least two-thirds "bare / sparse vegetation" in WorldCover; 58 of 115 cells steady in 2021 are at least one-third "tree cover" or "cropland"; only 6 of 60 cells slipping in 2021 are. WorldCover agrees strongly on lost cells, and half the time on steady ones: a 90 m cell often mixes palms with sand, roads and houses, and WorldCover calls sparse palms "bare".

## How to read it

- The flag mostly fires when a cell's vigour above bare sand has fallen to half of its best level: it tells an owner a fall is under way, typically a few years before the cell reads as bare. It does not see a loss that happens within a year or two.
- With a median stricter lead of 3 years and one loss in four missed, the farm card should present the forty-year history as context, and the slipping label as "a fall already under way", not as early warning years ahead.
- A fall in palm vigour is not proof of salt. The owner may have stopped watering, removed palms, or lost them to a pest. A cell cleared for a building or a road looks lost too. The satellite cannot say why.
- Cells are 90 m squares, not plots or farms. Labels describe palm vigour on a cell, never a farm's management.
- The sensors changed over the years (Landsat 5, 7, 8, 9); the bare-sand level is taken per year to follow them, and the sand step (0.031, largest at 2012 to 2013) is taken from the whole record.

## Still to do (WP-07)

Split the cells by a fixed line into a tuning half and a test half; tune on one half, freeze the rule in `docs/PREREG-BACKTEST.md`, run the test half once. Hand-check 20 cells (all misses and false alarms first) in true-colour imagery and record what happened on each.
