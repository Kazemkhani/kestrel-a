"""Labels for palm vigour on a cell: steady, slipping, lost or not_enough_data. Rule: docs/METHOD.md#labels.

Pure functions, no network, no files. Every input is a plain list or dict, so the rule can be tested on
invented series. The state for year Y uses only values up to and including Y (no look-ahead), which is
what lets the desk backtest ask "would the flag have fired before the cell was lost?".

A label describes the palm vigour on a cell. It never says why vigour changed.
"""

from __future__ import annotations

import statistics

RULE_VERSION = "v1-desk"
WINDOW = 3          # values in the recent window and in each earlier window
RECENT_SPAN = 5     # the recent window's values must all lie in the last RECENT_SPAN calendar years
VEGETATED_RUN = 3   # consecutive calendar years clearly above bare sand
SLIP_FRACTION = 0.5  # slipping: recent vigour above bare sand at or below this share of the best earlier level

STATES = ("steady", "slipping", "lost", "not_enough_data")


def sand_step(years: list[int], sand_median: list[float | None]) -> float:
    """The largest change of the reference sand's median between two consecutive calendar years."""
    pairs = [(a, b) for (ya, a), (yb, b) in zip(zip(years, sand_median), zip(years[1:], sand_median[1:]))
             if a is not None and b is not None and yb == ya + 1]
    if not pairs:
        raise ValueError("no two consecutive years of reference sand")
    return max(abs(b - a) for a, b in pairs)


def excess(years: list[int], values: list[float | None], bare: dict[int, float]) -> list[tuple[int, float]]:
    """(year, value minus that year's bare-sand level) for every year with both a value and a level."""
    return [(y, v - bare[y]) for y, v in zip(years, values) if v is not None and bare.get(y) is not None]


def _vegetated_run(points: list[tuple[int, float]], step: float) -> bool:
    """True when some VEGETATED_RUN consecutive calendar years all lie more than two sand steps above bare."""
    run, last = 0, None
    for y, e in points:
        if e > 2 * step and (last is None or y == last + 1) and run:
            run += 1
        elif e > 2 * step:
            run = 1
        else:
            run = 0
        last = y
        if run >= VEGETATED_RUN:
            return True
    return False


def _trailing_bare_start(points: list[tuple[int, float]], step: float) -> int | None:
    """First year of the unbroken run of bare values (at most one sand step above bare) that ends at the latest."""
    start = None
    for y, e in reversed(points):
        if e <= step:
            start = y
        else:
            break
    return start


def state_at(year: int, points: list[tuple[int, float]], step: float) -> tuple[str, str]:
    """(state, reason) for one year, from the (year, excess) points up to and including that year only."""
    upto = [(y, e) for y, e in points if y <= year]
    recent = upto[-WINDOW:]
    if len(recent) < WINDOW or recent[0][0] < year - RECENT_SPAN + 1:
        return "not_enough_data", f"fewer than {WINDOW} years with a value in the {RECENT_SPAN} years to {year}"
    if not _vegetated_run(upto, step):
        return "not_enough_data", (f"never more than two sand steps above bare sand for {VEGETATED_RUN} years "
                                   f"in a row up to {year}, so there is no palm vigour to follow")
    earlier = upto[:-WINDOW]
    if not _vegetated_run(earlier, step):
        return "steady", "vigour only in the most recent years: no earlier level to fall from"
    if all(e <= step for _, e in recent):
        return "lost", f"the latest {WINDOW} values are all within one sand step of bare sand, after earlier vigour"
    best = max(statistics.fmean(e for _, e in earlier[i:i + WINDOW]) for i in range(len(earlier) - WINDOW + 1))
    now = statistics.fmean(e for _, e in recent)
    if now <= SLIP_FRACTION * best:
        return "slipping", (f"mean vigour above bare sand over the latest {WINDOW} values is at or below "
                            f"{int(SLIP_FRACTION * 100)}% of its best earlier {WINDOW}-year level")
    return "steady", f"above {int(SLIP_FRACTION * 100)}% of its best earlier level and not bare"


def states_by_year(years: list[int], values: list[float | None], bare: dict[int, float], step: float) -> dict[int, str]:
    pts = excess(years, values, bare)
    return {y: state_at(y, pts, step)[0] for y in years}


def label(years: list[int], values: list[float | None], bare: dict[int, float], step: float) -> dict:
    """The label for the last year of the series, with since_year and the reason in words."""
    pts = excess(years, values, bare)
    last = years[-1]
    state, reason = state_at(last, pts, step)
    since = None
    if state == "lost":
        since = _trailing_bare_start(pts, step)
    elif state in ("slipping", "steady"):
        by_year = states_by_year(years, values, bare, step)
        since = last
        for y in reversed(years):
            if by_year[y] != state:
                break
            since = y
    return {"state": state, "since_year": since, "reason": reason, "rule_version": RULE_VERSION}


# ---------- the desk backtest ----------

def flags_v1(years, values, bare, step) -> dict[int, bool]:
    """The slipping flag (rule v1-desk) for each year, from data up to that year only."""
    return {y: s == "slipping" for y, s in states_by_year(years, values, bare, step).items()}


def flags_lower_than_last(years, values, bare, step) -> dict[int, bool]:
    """Simple rule: vigour lower than the previous year with a value, on a cell that is not lost and has palms."""
    by_year = states_by_year(years, values, bare, step)
    out, prev = {}, None
    for y, v in zip(years, values):
        out[y] = bool(v is not None and prev is not None and v < prev and by_year[y] in ("steady", "slipping"))
        if v is not None:
            prev = v
    return out


def flags_none(years, values, bare, step) -> dict[int, bool]:
    """Simple rule: no warning at all."""
    return {y: False for y in years}


RULES = {"slipping_v1": flags_v1, "lower_than_last_year": flags_lower_than_last, "no_warning": flags_none}


def score_cell(years, values, bare, step, flag_rule) -> dict:
    """One cell's backtest outcome under one flag rule.

    caught: lost, and the flag fired in a year before the lost year (lead = lost year minus first flag year)
    missed: lost, and the flag never fired before the lost year
    not_testable: lost, but the year before the lost year had no steady or slipping state to flag from
    false_alarm: steady now, and the flag fired in some year (it recovered, or the flag was wrong)
    still_slipping: slipping now (not yet known whether it will be lost)
    quiet_and_steady: steady now, the flag never fired
    no_label: not_enough_data now
    """
    lab = label(years, values, bare, step)
    flags = flag_rule(years, values, bare, step)
    fired = sorted(y for y, f in flags.items() if f)
    out = {"state": lab["state"], "since_year": lab["since_year"], "flag_years": fired}
    if lab["state"] == "lost":
        lost = lab["since_year"]
        out["lost_year"] = lost
        before = states_by_year(years, values, bare, step).get(lost - 1)
        if before not in ("steady", "slipping"):
            out["outcome"] = "not_testable"
            return out
        early = [y for y in fired if y < lost]
        if early:
            run_start = lost - 1
            while flags.get(run_start - 1):
                run_start -= 1
            out.update(outcome="caught", first_flag_year=early[0], lead_years=lost - early[0],
                       flag_on_year_before=bool(flags.get(lost - 1)),
                       lead_years_final_run=(lost - run_start) if flags.get(lost - 1) else None)
        else:
            out["outcome"] = "missed"
        return out
    if lab["state"] == "slipping":
        out["outcome"] = "still_slipping"
    elif lab["state"] == "steady":
        out["outcome"] = "false_alarm" if fired else "quiet_and_steady"
    else:
        out["outcome"] = "no_label"
    return out


def summarise(outcomes: list[dict]) -> dict:
    """Counts per outcome and the lead time as median and range (never a mean alone)."""
    keys = ("caught", "missed", "not_testable", "false_alarm", "still_slipping", "quiet_and_steady", "no_label")
    counts = {k: sum(1 for o in outcomes if o["outcome"] == k) for k in keys}
    leads = sorted(o["lead_years"] for o in outcomes if o["outcome"] == "caught")
    final = sorted(o["lead_years_final_run"] for o in outcomes
                   if o["outcome"] == "caught" and o.get("lead_years_final_run") is not None)
    return {"counts": counts,
            "lead_years": leads,
            "lead_years_median": statistics.median(leads) if leads else None,
            "lead_years_range": [leads[0], leads[-1]] if leads else None,
            "lead_years_final_run_median": statistics.median(final) if final else None,
            "lead_years_final_run_range": [final[0], final[-1]] if final else None,
            "caught_with_flag_on_year_before": sum(1 for o in outcomes if o.get("flag_on_year_before"))}
