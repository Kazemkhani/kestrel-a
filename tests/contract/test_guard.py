"""Self-test for scripts/guard.py.

A small clean tree is made in a temporary folder, git is initialised there, and one
bad file at a time is planted. Every bad example is built here at run time from parts,
so no committed file holds a real-looking secret or number. The real repository is
never touched.
"""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GUARD = ROOT / "scripts" / "guard.py"

DASHES = "-" * 5
KEY_HEADER = DASHES + "BEGIN " + "RSA " + "PRIVATE KEY" + DASHES
PHONE = "97" + "15" + "0" + "1234567"  # 12 digits starting 9715, built at run time
SA_JSON = '{"type": "service_account", "' + "private" + '_key": "x", "' + "client" + '_email": "a@b"}'
API_KEY = "AI" + "za" + "B" * 35


def git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def run_guard(cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GUARD), "--root", str(cwd)], capture_output=True, text=True)


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    (tmp_path / "README.md").write_text("A clean tree. The placeholder 971000000000 is allowed.\n")
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "meta.json").write_text('{"fixture": true, "value": 23.091234}\n')
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "add", "README.md", "data/meta.json")
    return tmp_path


def test_clean_tree_passes(tree):
    r = run_guard(tree)
    assert r.returncode == 0, r.stdout
    assert r.stdout.strip().splitlines()[-1] == "GUARD OK"


@pytest.mark.parametrize(
    "rel, content, reason",
    [
        ("notes.txt", KEY_HEADER + "\n", "private key"),
        ("web/contact.html", "<p>call " + PHONE + "</p>\n", "phone"),
        ("web/contact2.html", "<p>call +" + PHONE + "</p>\n", "phone"),
        ("web/contact3.html", "<p>call 05" + "01234567</p>\n", "phone"),
        (".env", "X=1\n", ".env"),
        ("private/farms.json", "{}\n", "private/"),
        ("var/events/x.json", "{}\n", "var/"),
        ("sa.json", SA_JSON + "\n", "service-account"),
        ("web/app.js", "const k = '" + API_KEY + "';\n", "API key"),
    ],
)
def test_each_bad_file_fails_then_passes_when_removed(tree, rel, content, reason):
    bad = tree / rel
    bad.parent.mkdir(parents=True, exist_ok=True)
    bad.write_text(content)
    git(tree, "add", "-f", rel)
    r = run_guard(tree)
    assert r.returncode == 1, r.stdout
    assert any(line.startswith("GUARD FAIL: " + rel) and reason in line for line in r.stdout.splitlines()), r.stdout
    git(tree, "rm", "-q", "--cached", rel)
    bad.unlink()
    r = run_guard(tree)
    assert r.returncode == 0, r.stdout


def test_big_file_fails_outside_frames_and_vendor(tree):
    big = b"\0" * (5 * 1024 * 1024 + 1)
    (tree / "web").mkdir()
    (tree / "web" / "big.bin").write_bytes(big)
    git(tree, "add", "web/big.bin")
    assert run_guard(tree).returncode == 1
    git(tree, "rm", "-q", "--cached", "web/big.bin")
    (tree / "web" / "big.bin").unlink()
    (tree / "data" / "frames").mkdir()
    (tree / "data" / "frames" / "big.png").write_bytes(big)
    git(tree, "add", "data/frames/big.png")
    assert run_guard(tree).returncode == 0


def test_staged_but_untracked_file_is_seen(tree):
    (tree / "late.txt").write_text(KEY_HEADER + "\n")
    git(tree, "add", "late.txt")
    assert run_guard(tree).returncode == 1


def test_hex_and_decimals_are_not_phones(tree):
    (tree / "lock.txt").write_text("sha256:ab0512345678901cd 53.0512345678 a9715012345678b\n")
    git(tree, "add", "lock.txt")
    r = run_guard(tree)
    assert r.returncode == 0, r.stdout
