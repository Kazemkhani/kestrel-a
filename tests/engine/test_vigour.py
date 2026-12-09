"""Tests for the pure parts of engine/vigour.py. Every number here is INVENTED for the test; none is a result."""

import numpy as np

from contract.check import _walk
from engine.vigour import annual_series, load_constants, ndvi, reflectance, scene_value, usable_mask

C = load_constants()


def test_constants_carry_their_sources():
    assert C["reflectance"]["source"].startswith("https://www.usgs.gov/")
    assert C["composite"]["min_observations_per_year"] >= 1
    assert C["checked_on"] == "2026-12-09"


def test_reflectance_uses_the_recorded_scale_and_nodata():
    dn = np.array([0, 10000], dtype=np.uint16)
    r = reflectance(dn, C)
    assert np.isnan(r[0])
    assert r[1] == C["reflectance"]["scale"] * 10000 + C["reflectance"]["offset"]


def test_usable_mask_needs_clear_and_no_cloud_shadow_or_fill():
    bits = C["qa_pixel_bits"]
    clear = 1 << bits["clear"]
    qa = np.array([clear, clear | (1 << bits["cloud"]), clear | (1 << bits["cloud_shadow"]), 1 << bits["fill"], 0, clear],
                  dtype=np.uint16)
    red = np.array([9000, 9000, 9000, 9000, 9000, 0], dtype=np.uint16)
    nir = np.array([12000] * 6, dtype=np.uint16)
    assert usable_mask(qa, red, nir, C, has_cirrus=False).tolist() == [True, False, False, False, False, False]


def test_cirrus_only_counts_where_the_sensor_has_it():
    bits = C["qa_pixel_bits"]
    qa = np.array([(1 << bits["clear"]) | (1 << bits["cirrus"])], dtype=np.uint16)
    red, nir = np.array([9000], dtype=np.uint16), np.array([12000], dtype=np.uint16)
    assert usable_mask(qa, red, nir, C, has_cirrus=True).tolist() == [False]
    assert usable_mask(qa, red, nir, C, has_cirrus=False).tolist() == [True]


def test_ndvi():
    assert abs(float(ndvi(np.array([0.1]), np.array([0.3]))[0]) - 0.5) < 1e-12


def test_scene_value_needs_the_clear_fraction():
    values = np.array([0.2, 0.4, 0.6, 0.8, 0.9])
    inside = np.array([True, True, True, True, False])
    usable = np.array([True, True, True, True, True])
    assert abs(scene_value(values, usable, inside, 0.8) - 0.5) < 1e-12
    usable_few = np.array([True, True, True, False, True])
    assert scene_value(values, usable_few, inside, 0.8) is None  # 3 of 4 usable is 75%
    assert scene_value(values, usable, np.zeros(5, bool), 0.8) is None


def test_annual_series_orders_years_and_nulls_thin_years():
    obs = {2001: [0.3, 0.1, 0.2, 0.4], 1999: [0.2] * 5, 2000: [0.5, 0.5]}  # invented
    s, counts = annual_series(obs, 1999, 2002, 4, "invented test source")
    assert s["years"] == [1999, 2000, 2001, 2002]
    assert s["values"][0] == 0.2
    assert s["values"][1] is None and "2" in s["why_missing"]["2000"]
    assert abs(s["values"][2] - 0.25) < 1e-9
    assert s["values"][3] is None and "0" in s["why_missing"]["2002"]
    assert counts["values"] == [5, 2, 4, 0]
    assert s["kind"] == "measured" and s["unit"] == "NDVI, no unit"


def test_series_pass_the_contract_shape():
    s, counts = annual_series({2000: [0.3] * 4}, 2000, 2001, 4, "invented test source")
    out: list[str] = []
    _walk({"series": s, "clear_observations": counts}, "x", out)
    assert out == []
