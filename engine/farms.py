"""Farm profiles: the small registry the morning line and the farm card read.

One JSON file per farm, format "saqi-farm-profile-1" (written out in fixtures/farms/README.md).

- Real farms live in private/farms/<farm_id>.json (private/ is gitignored and the guard refuses any
  file under it), or in the folder named by the environment variable SAQI_FARMS_DIR.
- The one committed farm is the stand-in F-00 in fixtures/farms/, which says "stand_in": true and
  "fixture": true. A committed profile that is not a stand-in is refused, so real data cannot be
  served from the public folder by mistake.

Loading never fills a gap with a default: a missing field stays missing, and the calculator refuses.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STANDIN_DIR = ROOT / "fixtures" / "farms"
PRIVATE_DIR = ROOT / "private" / "farms"
FORMAT = "saqi-farm-profile-1"
FARM_ID = re.compile(r"^F-\d{2}$")
LANGS = ("ur", "hi", "bn", "ml", "ar", "en")
WEEKDAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")


class FarmNotFound(LookupError):
    pass


class FarmProfileError(ValueError):
    pass


def private_dir() -> Path:
    env = os.environ.get("SAQI_FARMS_DIR")
    return Path(env) if env else PRIVATE_DIR


def farm_dirs() -> list[Path]:
    """Private registry first, so a real farm can never be shadowed by the stand-in."""
    return [private_dir(), STANDIN_DIR]


def load_farm(farm_id: str) -> dict:
    if not isinstance(farm_id, str) or not FARM_ID.match(farm_id):
        raise FarmNotFound(f"farm id must look like F-01, got {farm_id!r}")
    for folder in farm_dirs():
        path = folder / f"{farm_id}.json"
        if path.is_file():
            profile = json.loads(path.read_text(encoding="utf-8"))
            validate_profile(profile, public=(folder == STANDIN_DIR))
            if profile.get("farm_id") != farm_id:
                raise FarmProfileError(f"{path.name}: farm_id is {profile.get('farm_id')!r}")
            return profile
    raise FarmNotFound(f"no profile for {farm_id}")


def list_farms() -> list[str]:
    ids: set[str] = set()
    for folder in farm_dirs():
        if folder.is_dir():
            ids.update(p.stem for p in folder.glob("F-*.json") if FARM_ID.match(p.stem))
    return sorted(ids)


def validate_profile(profile: dict, public: bool) -> None:
    """Shape checks only. Missing measurements are allowed here: the calculator refuses on them."""
    if profile.get("format") != FORMAT:
        raise FarmProfileError(f"format must be {FORMAT!r}")
    if not isinstance(profile.get("stand_in"), bool) or not isinstance(profile.get("fixture"), bool):
        raise FarmProfileError("stand_in and fixture must be true or false")
    if public and not (profile["stand_in"] and profile["fixture"]):
        raise FarmProfileError("only a stand-in farm may live in the committed folder fixtures/farms/")
    if profile["stand_in"] and not str(profile.get("label", "")).startswith("STAND-IN"):
        raise FarmProfileError("a stand-in profile carries a label starting 'STAND-IN'")
    langs = profile.get("languages") or {}
    for who in ("owner", "worker"):
        if langs.get(who) is not None and langs[who] not in LANGS:
            raise FarmProfileError(f"languages.{who} must be one of {LANGS}")
    wd = profile.get("flush_weekday")
    if wd is not None and wd not in WEEKDAYS:
        raise FarmProfileError(f"flush_weekday must be one of {WEEKDAYS}")
    lines = profile.get("lines")
    if lines is not None:
        if not isinstance(lines, list):
            raise FarmProfileError("lines must be a list")
        seen = set()
        for line in lines:
            lid = line.get("line_id")
            if not lid or lid in seen:
                raise FarmProfileError(f"each line needs a unique line_id, got {lid!r}")
            seen.add(lid)
