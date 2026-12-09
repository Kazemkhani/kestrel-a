"""G8 claims: scan judge-facing text for sentences we never say.

Reads the `forbidden` and `review` fenced blocks in docs/RULES.md (format: regex ||| reason,
case-insensitive). Scans web/, docs/pitch/, docs/checkin2/, README.md, console/ and room/;
never docs/RULES.md itself or vendor/.

Prints "CLAIMS FAIL: <file>:<line>: <reason>" per forbidden match (exit 1),
"CLAIMS REVIEW: <file>:<line>: <reason>" per review match (no failure),
and ends "CLAIMS OK" when nothing forbidden is found.

Usage: uv run python scripts/claims.py [--root <repository folder>]
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

SCAN = ("web", "docs/pitch", "docs/checkin2", "README.md", "console", "room")
EXCLUDE = ("docs/RULES.md", "vendor/")
TEXT_SUFFIXES = {".md", ".html", ".htm", ".js", ".mjs", ".css", ".json", ".svg", ".txt"}


def read_rules(rules: Path) -> dict[str, list[tuple[re.Pattern, str]]]:
    blocks: dict[str, list[tuple[re.Pattern, str]]] = {"forbidden": [], "review": []}
    current = None
    for raw in rules.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if line.startswith("```"):
            name = line[3:].strip()
            current = name if current is None and name in blocks else None
            continue
        if current and "|||" in line:
            pattern, reason = (part.strip() for part in line.split("|||", 1))
            blocks[current].append((re.compile(pattern, re.IGNORECASE), reason))
    return blocks


def files_to_scan(root: Path) -> list[Path]:
    out: list[Path] = []
    for entry in SCAN:
        p = root / entry
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            out.extend(q for q in sorted(p.rglob("*")) if q.is_file() and q.suffix.lower() in TEXT_SUFFIXES)
    return [p for p in out if not p.relative_to(root).as_posix().startswith(EXCLUDE)]


def main(argv: list[str]) -> int:
    root = Path(argv[argv.index("--root") + 1]) if "--root" in argv else Path(__file__).resolve().parents[1]
    rules_path = root / "docs" / "RULES.md"
    if not rules_path.is_file():
        print("CLAIMS FAIL: docs/RULES.md: missing, so nothing can be checked")
        return 1
    rules = read_rules(rules_path)
    if not rules["forbidden"]:
        print("CLAIMS FAIL: docs/RULES.md: no forbidden block found")
        return 1
    failed = False
    for path in files_to_scan(root):
        rel = path.relative_to(root).as_posix()
        for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), start=1):
            for pattern, reason in rules["forbidden"]:
                if pattern.search(line):
                    print(f"CLAIMS FAIL: {rel}:{n}: {reason}")
                    failed = True
            for pattern, reason in rules["review"]:
                if pattern.search(line):
                    print(f"CLAIMS REVIEW: {rel}:{n}: {reason}")
    if failed:
        return 1
    print("CLAIMS OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
