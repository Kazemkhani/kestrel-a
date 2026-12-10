"""GET /api/morning-line: today's morning line for one farm, as JSON, with all of its working.

  GET /api/morning-line?farm=F-00&lang=ur[&date=2026-12-10]

Returns the calculator's morning structure (engine/morning.py: status, lines with minutes per line,
flush day, inputs, outputs, working, safety, sources) plus:
- spoken: the line in the asked language (voice/lines.py), with machine_translated and numbers_match;
- audio: a link to the voiced line when it has already been made and cached (voice/tts.py); this
  route never calls a text-to-speech service itself;
- label and credit_lines for any screen that shows it.

Errors: 404 for an unknown farm, 422 for a bad lang or date. A farm whose inputs are missing or stale
is not an error: it answers 200 with status "keep_usual" and the reason.
"""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse

from engine.farms import FarmNotFound, FarmProfileError
from engine.morning import run_for
from voice.lines import LANGS, render

router = APIRouter()
BAND = "STAND-IN DATA, NOT A RESULT"
CREDITS = [
    "Weather data by Open-Meteo.com (CC BY 4.0)",
    "Method: FAO Irrigation and Drainage Papers 56 and 29",
]


def morning_line(farm: str, lang: str, day: date | None = None) -> dict:
    m, profile, _ = run_for(farm, day)
    m["spoken"] = render(m["line_slots"], lang)
    m["label"] = BAND if m["fixture"] else None
    m["credit_lines"] = CREDITS
    m["advice_note"] = "Saqi advises. The owner decides."
    try:
        from voice.tts import cached_audio
        hit = cached_audio(m["spoken"]["text"], lang) if m["spoken"]["text"] else None
    except Exception:  # audio is optional; the line stands without it
        hit = None
    m["audio"] = ({"url": f"/api/morning-line/audio/{hit['hash']}.mp3", "voice": hit["voice_name"],
                   "model": hit["model"], "machine_voice": True}
                  if hit else None)
    return m


@router.get("/api/morning-line")
def get_morning_line(farm: str = Query(..., description="farm id, for example F-00"),
                     lang: str = Query("en", description="ur, bn, ml, ar or en"),
                     date_: str | None = Query(None, alias="date", description="YYYY-MM-DD, default today in the UAE")):
    if lang not in LANGS:
        raise HTTPException(422, f"lang must be one of {', '.join(LANGS)}")
    day = None
    if date_:
        try:
            day = date.fromisoformat(date_)
        except ValueError:
            raise HTTPException(422, "date must be YYYY-MM-DD") from None
    try:
        return morning_line(farm, lang, day)
    except FarmNotFound:
        raise HTTPException(404, f"no farm {farm}") from None
    except FarmProfileError as exc:
        raise HTTPException(422, f"farm profile {farm} is not valid: {exc}") from None


@router.get("/api/morning-line/audio/{name}")
def get_audio(name: str):
    from voice.tts import cached_path

    path = cached_path(name.removesuffix(".mp3"))
    if path is None:
        raise HTTPException(404, "no such audio")
    return FileResponse(path, media_type="audio/mpeg")
