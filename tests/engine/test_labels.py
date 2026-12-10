"""Tests for engine/labels.py. Every series here is INVENTED for the test; none is a result.

Bare-sand level 0.10 every year and a sand step of 0.03: bare means at most 0.13, vegetated more than 0.16.
"""

import pytest

from engine.labels import (RULE_VERSION, flags_lower_than_last, flags_none, flags_v1, label, sand_step, score_cell,
                           state_at, excess, summarise)

YEARS = list(range(1986, 2026))
BARE = {y: 0.10 for y in YEARS}
STEP = 0.03


def series(points: dict[int, float], default: float | None = 0.30) -> list[float | None]:
    return [points.get(y, default) for y in YEARS]


def lab(values):
    return label(YEARS, values, BARE, STEP)


def test_sand_step_is_the_largest_jump_between_consecutive_years():
    assert sand_step([2000, 2001, 2002, 2004], [0.08, 0.085, 0.10, 0.20]) == pytest.approx(0.015)


def test_flat_vigour_is_steady():
    out = lab(series({}))
    assert out["state"] == "steady" and out["rule_version"] == RULE_VERSION


def test_gradual_decline_then_bare_is_lost_since_the_first_bare_year():
    v = series({**{y: 0.30 - 0.03 * (y - 2010) for y in range(2010, 2016)}, **{y: 0.11 for y in range(2016, 2026)}})
    out = lab(v)
    assert out["state"] == "lost" and out["since_year"] == 2016


def test_fell_below_half_and_not_bare_is_slipping():
    # excess above bare falls from 0.20 to 0.06: below half, still more than one sand step above bare
    v = series({y: 0.16 for y in range(2020, 2026)})
    out = lab(v)
    assert out["state"] == "slipping" and out["since_year"] == 2022


def test_too_few_recent_values_is_not_enough_data():
    v = series({2023: None, 2024: None, 2025: None})
    assert lab(v)["state"] == "not_enough_data"


def test_never_vegetated_is_not_enough_data_not_steady():
    assert lab(series({}, default=0.11))["state"] == "not_enough_data"


def test_young_planting_is_steady():
    v = series({y: 0.30 for y in range(2021, 2026)}, default=0.11)
    assert lab(v)["state"] == "steady"


def test_no_look_ahead_the_state_for_a_year_ignores_later_values():
    v = series({**{y: 0.30 - 0.03 * (y - 2005) for y in range(2005, 2012)}, **{y: 0.11 for y in range(2012, 2026)}})
    full = excess(YEARS, v, BARE)
    for year in YEARS:
        cut = [x if y <= year else None for y, x in zip(YEARS, v)]
        assert state_at(year, full, STEP) == state_at(year, excess(YEARS, cut, BARE), STEP), year


def test_gradual_loss_is_caught_with_its_lead():
    v = series({**{y: 0.30 - 0.03 * (y - 2010) for y in range(2010, 2016)}, **{y: 0.11 for y in range(2016, 2026)}})
    out = score_cell(YEARS, v, BARE, STEP, flags_v1)
    assert out["outcome"] == "caught"
    assert out["lead_years"] == 2016 - out["first_flag_year"] and out["lead_years"] >= 1
    assert out["flag_on_year_before"] is True


def test_sudden_loss_is_missed():
    v = series({y: 0.11 for y in range(2016, 2026)})
    out = score_cell(YEARS, v, BARE, STEP, flags_v1)
    assert out["state"] == "lost" and out["outcome"] == "missed"


def test_a_dip_that_recovers_is_a_false_alarm():
    v = series({2010: 0.15, 2011: 0.14, 2012: 0.15})
    out = score_cell(YEARS, v, BARE, STEP, flags_v1)
    assert out["state"] == "steady" and out["outcome"] == "false_alarm" and out["flag_years"]


def test_never_flagged_steady_is_quiet():
    out = score_cell(YEARS, series({}), BARE, STEP, flags_v1)
    assert out["outcome"] == "quiet_and_steady"


def test_the_same_scoring_serves_every_rule():
    v = series({**{y: 0.30 - 0.03 * (y - 2010) for y in range(2010, 2016)}, **{y: 0.11 for y in range(2016, 2026)}})
    assert score_cell(YEARS, v, BARE, STEP, flags_none)["outcome"] == "missed"
    assert score_cell(YEARS, v, BARE, STEP, flags_lower_than_last)["outcome"] == "caught"


def test_summary_reports_median_and_range():
    outs = [{"outcome": "caught", "lead_years": n, "lead_years_final_run": n, "flag_on_year_before": True}
            for n in (1, 2, 6)] + [{"outcome": "missed"}, {"outcome": "false_alarm"}]
    s = summarise(outs)
    assert s["counts"]["caught"] == 3 and s["counts"]["missed"] == 1 and s["counts"]["false_alarm"] == 1
    assert s["lead_years_median"] == 2 and s["lead_years_range"] == [1, 6]
