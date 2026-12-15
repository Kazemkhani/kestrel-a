"""The guard: stops a key, a phone number or a private file from being committed.

Checks every tracked and staged file (git ls-files plus git diff --cached --name-only).
Prints "GUARD OK", or one "GUARD FAIL: <file>: <reason>" line per problem and exits 1.

Usage: uv run python scripts/guard.py [--root <repository folder>]

The patterns are assembled from parts so that this file does not trip itself.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

MAX_BYTES = 5 * 1024 * 1024
BIG_FILE_OK = ("data/frames/", "vendor/")
# The home page's film (two cuts, each under FILM_MAX_BYTES) is the one other big file allowed.
FILM_DIR = "web/film/"
FILM_MAX_BYTES = 12 * 1024 * 1024
PLACEHOLDER = "971" + "000000000"

DASHES = "-" * 5
KEY_HEADER = re.compile(DASHES + "BEGIN [A-Z ]*" + "PRIVATE KEY" + DASHES)
SA_PRIVATE = '"private' + '_key"'
SA_EMAIL = '"client' + '_email"'
API_KEY = re.compile("AI" + "za" + r"[0-9A-Za-z_\-]{35}")
# 9 or more digits starting 971 or 05, not glued to letters, digits or a decimal point.
PHONE = re.compile(r"(?<![0-9A-Za-z.])(?:971\d{6,}|05\d{7,})(?![0-9A-Za-z])")


def git_files(root: Path) -> list[str]:
    def run(*args: str) -> list[str]:
        out = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout
        return [line for line in out.splitlines() if line]

    files = set(run("ls-files")) | set(run("diff", "--cached", "--name-only", "--diff-filter=ACMR"))
    return sorted(files)


def check_file(root: Path, rel: str) -> list[str]:
    fails: list[str] = []
    parts = rel.split("/")
    if parts[0] in ("private", "var"):
        fails.append(f"path under {parts[0]}/ is never committed")
    if parts[-1] == ".env":
        fails.append("a .env file is never committed")
    path = root / rel
    if not path.is_file():
        return fails
    size = path.stat().st_size
    if rel.startswith(FILM_DIR) and rel.endswith(".mp4"):
        if size > FILM_MAX_BYTES:
            fails.append(f"film over 12 MB ({size} bytes)")
    elif size > MAX_BYTES and not rel.startswith(BIG_FILE_OK):
        fails.append(f"file over 5 MB ({size} bytes) outside data/frames/ and vendor/")
    data = path.read_bytes()
    if b"\0" in data[:8192]:
        return fails  # binary: size and path rules only
    text = data.decode("utf-8", errors="replace")
    if KEY_HEADER.search(text):
        fails.append("private key header")
    if SA_PRIVATE in text and SA_EMAIL in text:
        fails.append("service-account JSON")
    if API_KEY.search(text):
        fails.append("API key shaped string")
    for m in PHONE.finditer(text):
        if m.group(0) != PLACEHOLDER:
            line = text.count("\n", 0, m.start()) + 1
            fails.append(f"phone number shaped digits on line {line}")
            break
    return fails


def main(argv: list[str]) -> int:
    root = Path(argv[argv.index("--root") + 1]) if "--root" in argv else Path.cwd()
    try:
        files = git_files(root)
    except subprocess.CalledProcessError as exc:
        print(f"GUARD FAIL: (git): could not list files ({exc})")
        return 1
    problems = [(rel, reason) for rel in files for reason in check_file(root, rel)]
    for rel, reason in problems:
        print(f"GUARD FAIL: {rel}: {reason}")
    if problems:
        return 1
    print("GUARD OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
