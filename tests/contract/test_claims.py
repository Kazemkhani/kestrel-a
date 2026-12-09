"""Self-test for scripts/claims.py: a forbidden phrase in web/ fails; the same phrase in docs/RULES.md does not."""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLAIMS = ROOT / "scripts" / "claims.py"
PHRASE = "salinity" + " map"  # assembled so this test file holds no forbidden phrase


def make_tree(tmp_path: Path) -> Path:
    (tmp_path / "docs").mkdir()
    shutil.copyfile(ROOT / "docs" / "RULES.md", tmp_path / "docs" / "RULES.md")
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "index.html").write_text("<p>Palm vigour from Landsat.</p>\n")
    (tmp_path / "README.md").write_text("Saqi.\n")
    return tmp_path


def run(root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(CLAIMS), "--root", str(root)], capture_output=True, text=True)


def test_clean_tree_passes(tmp_path):
    r = run(make_tree(tmp_path))
    assert r.returncode == 0, r.stdout
    assert r.stdout.strip().splitlines()[-1] == "CLAIMS OK"


def test_forbidden_phrase_in_web_fails(tmp_path):
    root = make_tree(tmp_path)
    (root / "web" / "card.html").write_text(f"<p>A {PHRASE} of Liwa.</p>\n")
    r = run(root)
    assert r.returncode == 1
    assert "CLAIMS FAIL: web/card.html:1:" in r.stdout


def test_same_phrase_in_rules_does_not_fail(tmp_path):
    root = make_tree(tmp_path)
    with open(root / "docs" / "RULES.md", "a") as f:
        f.write(f"\nNever say {PHRASE}.\n")
    r = run(root)
    assert r.returncode == 0, r.stdout


def test_review_phrase_is_listed_not_failed(tmp_path):
    root = make_tree(tmp_path)
    (root / "web" / "x.html").write_text("<p>real-time</p>\n")
    r = run(root)
    assert r.returncode == 0
    assert "CLAIMS REVIEW: web/x.html:1:" in r.stdout


def test_missing_rules_file_fails(tmp_path):
    root = make_tree(tmp_path)
    (root / "docs" / "RULES.md").unlink()
    r = run(root)
    assert r.returncode == 1
