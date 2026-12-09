"""Saqi contract checker, contract version 1 (docs/CONTRACT.md).

Usage: uv run python contract/check.py <folder> [--part]

Prints one line per failure, "CONTRACT FAIL: <file>: <reason>", and exits 1,
or prints "CONTRACT OK: <n> files, fixture=<true|false>" and exits 0.
--part means the folder is part of a bundle, so meta.json is not required.
"""

from __future__ import annotations

import fnmatch
import json
import sys
from pathlib import Path

CONTRACT_VERSION = "1"
PRODUCT = "saqi"
KINDS = ("measured", "simulated")

# Top-level keys each known file must hold (docs/CONTRACT.md section 2).
REQUIRED_KEYS: list[tuple[str, tuple[str, ...]]] = [
    ("meta.json", ("contract_version", "product", "built_at", "commit", "period", "sources")),
    ("place.json", ("cluster", "plots", "credit_line")),
    ("vigour.json", ("index", "method_ref", "plots")),
    ("frames/frames.json", ("bbox", "pixel_size_m", "encoding", "crs", "corners", "years", "credit_line")),
    ("terrain/terrain.json", ("bbox", "crs", "corners", "pixel_size_m", "encoding", "credit_line")),
    ("farms/*.json", ("consent_tier", "plots", "irrigation_method", "palm_count", "lines", "well_readings", "follow_days")),
    ("morning/*/*.json", ("status", "inputs", "outputs", "safety", "line_slots")),
    ("voice/*/*.json", ("lines",)),
    ("evidence.json", ("backtest", "bucket_tests", "well_readings", "follow_runs", "confirmations", "cautions", "tested_on")),
    ("summary.json", ("headlines",)),
    ("proof/tests.json", ("tests",)),
]


def _is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _nonempty_str(v) -> bool:
    return isinstance(v, str) and v.strip() != ""


def _check_number(obj: dict, where: str, out: list[str]) -> None:
    kind = obj.get("kind")
    if kind not in KINDS:
        out.append(f"{where}: number object kind must be measured or simulated, found {kind!r}")
    if not _nonempty_str(obj.get("source")):
        out.append(f"{where}: number object has no source")
    if kind == "simulated" and not _nonempty_str(obj.get("assumption")):
        out.append(f"{where}: simulated number has no assumption")
    value = obj.get("value")
    if value is None:
        if not _nonempty_str(obj.get("why_missing")):
            out.append(f"{where}: null value has no why_missing")
    elif not _is_number(value):
        out.append(f"{where}: value must be a number or null, found {type(value).__name__}")


def _check_series(obj: dict, where: str, out: list[str]) -> None:
    years, values = obj.get("years"), obj.get("values")
    if not isinstance(years, list) or not isinstance(values, list):
        out.append(f"{where}: series years and values must be lists")
        return
    if len(years) != len(values):
        out.append(f"{where}: series years and values are not of equal length ({len(years)} and {len(values)})")
    for key in ("kind", "unit", "source"):
        if key not in obj:
            out.append(f"{where}: series has no {key}")
    if obj.get("kind") not in KINDS:
        out.append(f"{where}: series kind must be measured or simulated")
    reasons = obj.get("why_missing") or {}
    for year, value in zip(years, values):
        if value is None:
            if not isinstance(reasons, dict) or not _nonempty_str(reasons.get(str(year))):
                out.append(f"{where}: series value for {year} is null with no why_missing")
        elif not _is_number(value):
            out.append(f"{where}: series value for {year} is not a number")


def _walk(node, where: str, out: list[str]) -> None:
    if isinstance(node, dict):
        if "value" in node and "unit" in node:
            _check_number(node, where, out)
        if "years" in node and "values" in node:
            _check_series(node, where, out)
        for key, child in node.items():
            _walk(child, f"{where}.{key}", out)
    elif isinstance(node, list):
        for i, child in enumerate(node):
            _walk(child, f"{where}[{i}]", out)


def _required_for(rel: str) -> tuple[str, ...]:
    for pattern, keys in REQUIRED_KEYS:
        if fnmatch.fnmatchcase(rel, pattern) and rel.count("/") == pattern.count("/"):
            return keys
    return ()


def check_folder(folder, part: bool = False) -> tuple[list[str], int, bool | None]:
    """Return (failures, number of files read, the bundle's fixture flag or None)."""
    folder = Path(folder)
    out: list[str] = []
    files = sorted(p for p in folder.rglob("*.json") if p.is_file())
    flags: dict[str, bool] = {}
    for path in files:
        rel = path.relative_to(folder).as_posix()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            out.append(f"{rel}: not valid UTF-8 JSON ({exc})")
            continue
        if not isinstance(data, dict):
            out.append(f"{rel}: top level must be an object")
            continue
        if not isinstance(data.get("fixture"), bool):
            out.append(f"{rel}: no boolean top-level fixture")
        else:
            flags[rel] = data["fixture"]
        for key in _required_for(rel):
            if key not in data:
                out.append(f"{rel}: missing top-level key {key}")
        if rel == "meta.json":
            if data.get("contract_version") != CONTRACT_VERSION:
                out.append(f"{rel}: contract_version must be {CONTRACT_VERSION!r}")
            if data.get("product") != PRODUCT:
                out.append(f"{rel}: product must be {PRODUCT!r}")
        _walk(data, rel, out)
    if not part and not (folder / "meta.json").is_file():
        out.append("meta.json: missing (a whole bundle needs it; pass --part for part of a bundle)")
    if len(set(flags.values())) > 1:
        trues = sorted(k for k, v in flags.items() if v)
        falses = sorted(k for k, v in flags.items() if not v)
        out.append(f"(bundle): fixture flags disagree: true in {trues}, false in {falses}")
    fixture = next(iter(flags.values())) if len(set(flags.values())) == 1 else None
    return out, len(files), fixture


def main(argv: list[str]) -> int:
    args = [a for a in argv if not a.startswith("--")]
    part = "--part" in argv
    if len(args) != 1:
        print("usage: check.py <folder> [--part]")
        return 2
    folder = Path(args[0])
    if not folder.is_dir():
        print(f"CONTRACT FAIL: {folder}: not a folder")
        return 1
    fails, n, fixture = check_folder(folder, part=part)
    if fails:
        for f in fails:
            print(f"CONTRACT FAIL: {f}")
        return 1
    flag = "true" if fixture else "false" if fixture is False else "none"
    print(f"CONTRACT OK: {n} files, fixture={flag}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
