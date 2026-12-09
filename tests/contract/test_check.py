"""Tests for contract/check.py. Every bad example is built inside the test, never committed."""

import json
import subprocess
import sys
from pathlib import Path

from contract.check import check_folder

ROOT = Path(__file__).resolve().parents[2]


def write(folder: Path, rel: str, obj) -> None:
    p = folder / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj))


def good_meta(fixture=True):
    return {
        "fixture": fixture,
        "contract_version": "1",
        "product": "saqi",
        "built_at": "2026-12-10T08:00:00+04:00",
        "commit": "test",
        "period": {"from": "1985", "to": "2025"},
        "sources": [],
    }


def number(**over):
    n = {"value": 1.0, "unit": "litres", "kind": "measured", "source": "a test"}
    n.update(over)
    return n


def test_good_minimal_bundle_passes(tmp_path):
    write(tmp_path, "meta.json", good_meta())
    fails, n, fixture = check_folder(tmp_path)
    assert fails == []
    assert n == 1
    assert fixture is True


def test_fixture_flag_missing_fails(tmp_path):
    meta = good_meta()
    del meta["fixture"]
    write(tmp_path, "meta.json", meta)
    fails, _, _ = check_folder(tmp_path)
    assert any("fixture" in f for f in fails)


def test_fixture_flags_disagree_fails(tmp_path):
    write(tmp_path, "meta.json", good_meta(True))
    write(tmp_path, "other.json", {"fixture": False})
    fails, _, _ = check_folder(tmp_path)
    assert any("disagree" in f for f in fails)


def test_number_without_kind_fails(tmp_path):
    write(tmp_path, "meta.json", good_meta())
    n = number()
    del n["kind"]
    write(tmp_path, "other.json", {"fixture": True, "x": n})
    fails, _, _ = check_folder(tmp_path)
    assert any("kind" in f for f in fails)


def test_simulated_without_assumption_fails(tmp_path):
    write(tmp_path, "meta.json", good_meta())
    write(tmp_path, "other.json", {"fixture": True, "x": number(kind="simulated")})
    fails, _, _ = check_folder(tmp_path)
    assert any("assumption" in f for f in fails)


def test_null_without_why_missing_fails(tmp_path):
    write(tmp_path, "meta.json", good_meta())
    write(tmp_path, "other.json", {"fixture": True, "x": number(value=None)})
    fails, _, _ = check_folder(tmp_path)
    assert any("why_missing" in f for f in fails)


def test_null_with_why_missing_passes(tmp_path):
    write(tmp_path, "meta.json", good_meta())
    write(tmp_path, "other.json", {"fixture": True, "x": number(value=None, why_missing="not measured yet")})
    fails, _, _ = check_folder(tmp_path)
    assert fails == []


def test_series_lengths_disagree_fails(tmp_path):
    write(tmp_path, "meta.json", good_meta())
    s = {"years": [2000, 2001], "values": [0.3], "kind": "measured", "unit": "NDVI, no unit", "source": "t"}
    write(tmp_path, "other.json", {"fixture": True, "s": s})
    fails, _, _ = check_folder(tmp_path)
    assert any("equal length" in f for f in fails)


def test_series_null_year_needs_reason(tmp_path):
    write(tmp_path, "meta.json", good_meta())
    s = {"years": [2000, 2001], "values": [0.3, None], "kind": "measured", "unit": "NDVI, no unit", "source": "t"}
    write(tmp_path, "other.json", {"fixture": True, "s": s})
    fails, _, _ = check_folder(tmp_path)
    assert any("2001" in f for f in fails)
    s["why_missing"] = {"2001": "too few clear images"}
    write(tmp_path, "other.json", {"fixture": True, "s": s})
    fails, _, _ = check_folder(tmp_path)
    assert fails == []


def test_meta_wrong_version_fails(tmp_path):
    meta = good_meta()
    meta["contract_version"] = "2"
    write(tmp_path, "meta.json", meta)
    fails, _, _ = check_folder(tmp_path)
    assert any("contract_version" in f for f in fails)


def test_meta_missing_fails_unless_part(tmp_path):
    write(tmp_path, "other.json", {"fixture": False})
    fails, _, _ = check_folder(tmp_path)
    assert any("meta.json" in f for f in fails)
    fails, _, _ = check_folder(tmp_path, part=True)
    assert fails == []


def test_known_file_missing_key_fails(tmp_path):
    write(tmp_path, "meta.json", good_meta())
    write(tmp_path, "vigour.json", {"fixture": True, "index": "NDVI", "plots": []})
    fails, _, _ = check_folder(tmp_path)
    assert any("method_ref" in f for f in fails)


def test_morning_file_missing_key_fails(tmp_path):
    write(tmp_path, "meta.json", good_meta())
    write(tmp_path, "morning/F-00/2026-12-11.json", {"fixture": True, "status": "keep_usual"})
    fails, _, _ = check_folder(tmp_path)
    assert any("safety" in f for f in fails)


def test_cli_prints_ok_and_fail(tmp_path):
    write(tmp_path, "meta.json", good_meta())
    ok = subprocess.run([sys.executable, str(ROOT / "contract/check.py"), str(tmp_path)], capture_output=True, text=True)
    assert ok.returncode == 0
    assert ok.stdout.strip().splitlines()[-1] == "CONTRACT OK: 1 files, fixture=true"
    write(tmp_path, "other.json", {"fixture": True, "x": number(kind="guessed")})
    bad = subprocess.run([sys.executable, str(ROOT / "contract/check.py"), str(tmp_path)], capture_output=True, text=True)
    assert bad.returncode == 1
    assert bad.stdout.startswith("CONTRACT FAIL:")
