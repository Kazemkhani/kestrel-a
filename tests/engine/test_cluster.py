"""Tests for engine/cluster.py helpers (on INVENTED arrays) and for the committed cluster bundle's schema."""

import json
from pathlib import Path

import numpy as np

from contract.check import check_folder
from engine.cluster import cell_blocks, had_cover, order_cells
from engine.labels import RULE_VERSION, STATES

ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "cluster"


def load(name):
    return json.loads((BUNDLE / name).read_text(encoding="utf-8"))


def test_cell_blocks_groups_three_by_three_pixels():
    a = np.arange(36).reshape(6, 6)
    b = cell_blocks(a, 3)
    assert b.shape == (2, 2, 9)
    assert sorted(b[0, 1]) == [3, 4, 5, 9, 10, 11, 15, 16, 17]


def test_had_cover_needs_three_consecutive_vegetated_years():
    bare = np.array([0.1, 0.1, 0.1, 0.1, 0.1])
    med = np.full((5, 1, 2), 0.1)
    med[1:4, 0, 0] = 0.3              # three years in a row
    med[[0, 2, 4], 0, 1] = 0.3        # three years, never in a row
    out = had_cover(med, bare, step=0.03)
    assert out[0, 0] and not out[0, 1]


def test_cells_are_numbered_north_to_south_then_west_to_east():
    assert order_cells([1, 0, 0], [0, 5, 2]) == [2, 1, 0]


def test_bundle_passes_the_contract_and_is_real():
    fails, n, fixture = check_folder(BUNDLE)
    assert fails == [] and n >= 5 and fixture is False


def test_every_cell_has_a_series_and_a_label_from_the_written_rule():
    vig, place = load("vigour.json"), load("place.json")
    ids = [p["plot_id"] for p in vig["plots"]]
    assert ids == [p["plot_id"] for p in place["plots"]] and len(ids) == len(set(ids))
    for p in vig["plots"]:
        assert p["label"]["state"] in STATES and p["label"]["rule_version"] == RULE_VERSION
        assert len(p["series"]["years"]) == len(p["series"]["values"])
        assert p["series"]["kind"] == "measured" and p["series"]["unit"] == "NDVI, no unit"
    assert vig["screen_line"] == "Palm vigour from Landsat (satellite), not a salt measurement"
    assert all(p["farm_code"] is None for p in place["plots"])


def test_summary_headlines_are_number_objects_that_add_up_and_point_to_evidence():
    s, vig, ev = load("summary.json"), load("vigour.json"), load("evidence.json")
    heads = {h["id"]: h for h in s["headlines"]}
    for h in heads.values():
        assert h["kind"] in ("measured", "simulated") and h["unit"] and h["source"]
        assert h["kind"] != "simulated" or h["assumption"]
        node = ev
        for part in h["evidence_ref"].split("."):
            node = node[part]
    states = [p["label"]["state"] for p in vig["plots"]]
    assert heads["cells"]["value"] == len(states)
    assert heads["lost_2025"]["value"] == states.count("lost")
    assert heads["slipping_2025"]["value"] == states.count("slipping")
    assert (heads["lost_2025"]["value"] + heads["slipping_2025"]["value"] + heads["steady_2025"]["value"]
            + heads["no_label_2025"]["value"]) == heads["cells"]["value"]
    assert sum(s["lost_by_year"]["values"]) == heads["lost_2025"]["value"]


def test_backtest_counts_cover_every_cell_and_lead_is_median_and_range():
    ev, vig = load("evidence.json"), load("vigour.json")
    for rule in ev["backtest"]["rules"].values():
        total = sum(rule[k]["value"] for k in ("caught", "missed", "not_testable", "false_alarm", "still_slipping",
                                               "quiet_and_steady", "no_label"))
        assert total == len(vig["plots"])
        assert "lead_years_median" in rule and "lead_years_range" in rule
