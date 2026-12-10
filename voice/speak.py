"""Voice one farm's morning line in the six languages, and write the files the console and pages read.

  python -m voice.speak --farm F-00 --date 2026-12-10 [--langs ur,hi,bn,ml,ar,en] [--no-audio]

For the stand-in farm it writes data/voice/F-00/<date>.json and data/audio/F-00/<date>-<lang>.mp3
(docs/CONTRACT.md section 2); for a real farm, private/voice/ and private/audio/ (never committed).
Text to speech goes through voice/tts.py: cached by text hash, key from ELEVENLABS_API_KEY only,
characters logged to var/elevenlabs-usage.jsonl. A line whose numbers do not match is not voiced.
Last line: "SPEAK OK <farm> <date>: <langs> numbers_match=all characters=<n>".
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import date
from pathlib import Path

from engine.morning import run_for
from voice import tts
from voice.lines import LANGS, render

ROOT = Path(__file__).resolve().parents[1]


def speak(farm_id: str, day: date, langs=LANGS, audio: bool = True) -> tuple[dict, int]:
    m, farm, _ = run_for(farm_id, day)
    public = bool(farm.get("stand_in"))
    vdir = (ROOT / "data" / "voice" if public else ROOT / "private" / "voice") / farm_id
    adir = (ROOT / "data" / "audio" if public else ROOT / "private" / "audio") / farm_id
    chars = 0
    lines = {}
    for lang in langs:
        r = render(m["line_slots"], lang)
        entry = {"text": r["text"], "audio": None, "template_version": r["template_version"],
                 "template_checked_by_role": None if r["machine_translated"] else "written in English by the team",
                 "machine_translated": r["machine_translated"], "numbers_match": r["numbers_match"],
                 "provider": None, "text_hash": None}
        if r["text"] and audio:
            out = tts.synthesise(r["text"], lang)
            chars += out["characters"]
            adir.mkdir(parents=True, exist_ok=True)
            dest = adir / f"{day.isoformat()}-{lang}.mp3"
            shutil.copy(out["path"], dest)
            entry.update(audio=dest.relative_to(ROOT).as_posix(), text_hash=out["hash"],
                         provider=f"ElevenLabs {out['model']}, voice {out['voice_name']} (machine voice)")
        lines[lang] = entry
    doc = {"fixture": bool(m["fixture"]), "farm_code": farm_id, "date": day.isoformat(), "status": m["status"],
           "machine_voice": True, "lines": lines}
    vdir.mkdir(parents=True, exist_ok=True)
    (vdir / f"{day.isoformat()}.json").write_text(json.dumps(doc, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                                                  encoding="utf-8")
    return doc, chars


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m voice.speak")
    ap.add_argument("--farm", required=True)
    ap.add_argument("--date", required=True)
    ap.add_argument("--langs", default=",".join(LANGS))
    ap.add_argument("--no-audio", action="store_true")
    a = ap.parse_args(argv)
    langs = [x for x in a.langs.split(",") if x]
    doc, chars = speak(a.farm, date.fromisoformat(a.date), langs, audio=not a.no_audio)
    ok = all(v["numbers_match"] for v in doc["lines"].values())
    print(f"SPEAK {'OK' if ok else 'FAIL'} {a.farm} {a.date}: {','.join(langs)} "
          f"numbers_match={'all' if ok else 'not all'} characters={chars}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
