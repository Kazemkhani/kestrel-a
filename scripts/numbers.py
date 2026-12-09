"""G9 numbers: every number in the pitch must come from the bundle or the allowed list.

Off until Lane 5 creates docs/pitch/ALLOWED-NUMBERS.txt (WP-22). Then every number in
docs/pitch/*.md must appear in data/summary.json, data/evidence.json or the allowed list.
Prints "NUMBERS OK" or one "NUMBERS FAIL: <file>: <number>" line per stray number.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NUMBER = re.compile(r"(?<![\w.])\d+(?:[.,]\d+)*(?![\w])")


def numbers_in(text: str) -> set[str]:
    return {m.group(0).replace(",", "") for m in NUMBER.finditer(text)}


def main() -> int:
    allowed_file = ROOT / "docs" / "pitch" / "ALLOWED-NUMBERS.txt"
    if not allowed_file.is_file():
        print("G9 NUMBERS: NOT YET ON (WP-22 switches it on)")
        return 0
    known = numbers_in(allowed_file.read_text(encoding="utf-8"))
    for name in ("summary.json", "evidence.json"):
        p = ROOT / "data" / name
        if p.is_file():
            known |= numbers_in(p.read_text(encoding="utf-8"))
    stray = []
    for md in sorted((ROOT / "docs" / "pitch").glob("*.md")):
        for num in sorted(numbers_in(md.read_text(encoding="utf-8")) - known):
            stray.append((md.relative_to(ROOT).as_posix(), num))
    for rel, num in stray:
        print(f"NUMBERS FAIL: {rel}: {num}")
    if stray:
        return 1
    print("NUMBERS OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
