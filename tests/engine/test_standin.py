"""The stand-in bundle: byte-identical on every run, passes the checker, and holds the awkward cases."""

import json
import subprocess
import sys
from pathlib import Path

from contract.check import check_folder
from engine.standin import build_bundle, install

ROOT = Path(__file__).resolve().parents[2]


def files_of(folder: Path) -> dict[str, bytes]:
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()}


def test_two_runs_are_byte_identical(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    build_bundle(a)
    build_bundle(b)
    assert files_of(a) == files_of(b)
    assert len(files_of(a)) >= 9


def test_bundle_passes_the_checker(tmp_path):
    build_bundle(tmp_path)
    fails, n, fixture = check_folder(tmp_path)
    assert fails == []
    assert fixture is True
    assert n >= 8


def test_awkward_cases_exist(tmp_path):
    build_bundle(tmp_path)
    morning = json.loads((tmp_path / "morning/F-00/2026-12-11.json").read_text())
    assert morning["status"] == "keep_usual"
    assert any(v.get("value") is None and v.get("why_missing") for v in morning["inputs"].values())
    vigour = json.loads((tmp_path / "vigour.json").read_text())
    states = {p["plot_id"]: p["label"]["state"] for p in vigour["plots"]}
    assert "not_enough_data" in states.values()
    x04 = next(p for p in vigour["plots"] if p["plot_id"] == "X-04")
    assert x04["label"]["state"] == "failing"
    assert x04["series"]["values"][-1] > x04["series"]["values"][x04["series"]["years"].index(2016)]


def test_install_refuses_a_real_bundle(tmp_path):
    bundle, data = tmp_path / "bundle", tmp_path / "data"
    build_bundle(bundle)
    data.mkdir()
    (data / "meta.json").write_text(json.dumps({"fixture": False}))
    assert install(bundle, data) is False
    assert json.loads((data / "meta.json").read_text()) == {"fixture": False}


def test_install_copies_into_empty_data(tmp_path):
    bundle, data = tmp_path / "bundle", tmp_path / "data"
    build_bundle(bundle)
    data.mkdir()
    assert install(bundle, data) is True
    assert files_of(bundle).items() <= files_of(data).items()


def test_cli_runs(tmp_path):
    r = subprocess.run([sys.executable, "-m", "engine.standin", "--out", str(tmp_path / "x")], capture_output=True, text=True, cwd=ROOT)
    assert r.returncode == 0, r.stderr
    assert r.stdout.strip().splitlines()[-1].startswith("STANDIN OK")
