"""Text to speech for the morning line: ElevenLabs `eleven_v4`, one chosen voice per language.

Voices and settings were chosen on 10 December 2026 (brand/saqi-sound VOICES.md in the team pack):
library voices, nothing cloned. English had no voice chosen; the Arabic (Emirati) voice reads the
English line for judges, through the same multilingual model.

- Audio is cached by a hash of (model, voice, language, settings, text), so the same line is never
  paid for twice. Cache: var/audio-cache/ (gitignored) or SAQI_AUDIO_CACHE. Committed stand-in audio
  in data/audio/ is found through data/voice/*/*.json.
- The key is read only from the environment variable ELEVENLABS_API_KEY in the shell that runs the
  command (on the team laptop: `export ELEVENLABS_API_KEY=$(security find-generic-password -s elevenlabs-api -w)`).
  It is never printed, logged, written to a file or sent anywhere but the ElevenLabs API.
- Every call's characters are appended to var/elevenlabs-usage.jsonl (gitignored).
- The browser never calls ElevenLabs. Only this module, on the server or a teammate's laptop, does.
"""

from __future__ import annotations

import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "eleven_v4"
OUTPUT_FORMAT = "mp3_44100_192"
URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
SETTINGS = {"stability": 0.6, "similarity_boost": 0.75, "style": 0, "use_speaker_boost": True, "speed": 0.95}
VOICES = {
    "ur": {"voice_id": "UT6USLtoAlXHj5k4sOLY", "voice_name": "Reva - Warm Urdu Narration"},
    # Hindi: no voice chosen by ear yet; the Urdu winner reads it through the multilingual model.
    "hi": {"voice_id": "UT6USLtoAlXHj5k4sOLY", "voice_name": "Reva - Warm Urdu Narration (reading Hindi)"},
    "bn": {"voice_id": "eM84FpDatw6DWP4RF1iB", "voice_name": "Aslam Hasib - Warm, Trust & Professional"},
    "ml": {"voice_id": "ZDJM0nlhLoAeknyir3H0", "voice_name": "Manikandan - Calm Customer Care"},
    "ar": {"voice_id": "cWKuRwIA5GW57OPMLC3A", "voice_name": "Mohammed - Emirati"},
    "en": {"voice_id": "cWKuRwIA5GW57OPMLC3A", "voice_name": "Mohammed - Emirati (reading English)"},
}
UAE = timezone(timedelta(hours=4))


def cache_dir() -> Path:
    return Path(os.environ.get("SAQI_AUDIO_CACHE") or ROOT / "var" / "audio-cache")


def usage_log() -> Path:
    return ROOT / "var" / "elevenlabs-usage.jsonl"


def text_hash(text: str, lang: str) -> str:
    v = VOICES[lang]
    key = json.dumps({"model": MODEL, "voice": v["voice_id"], "lang": lang, "settings": SETTINGS,
                      "format": OUTPUT_FORMAT, "text": text}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:32]


def _committed_index() -> dict[str, Path]:
    idx: dict[str, Path] = {}
    for vf in sorted((ROOT / "data" / "voice").glob("*/*.json")):
        try:
            doc = json.loads(vf.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for line in (doc.get("lines") or {}).values():
            h, audio = line.get("text_hash"), line.get("audio")
            if h and audio and (ROOT / audio).is_file():
                idx[h] = ROOT / audio
    return idx


def cached_path(h: str) -> Path | None:
    if not h or not all(ch in "0123456789abcdef" for ch in h):
        return None
    p = cache_dir() / f"{h}.mp3"
    if p.is_file():
        return p
    return _committed_index().get(h)


def cached_audio(text: str, lang: str) -> dict | None:
    h = text_hash(text, lang)
    p = cached_path(h)
    return {"hash": h, "path": p, "model": MODEL, **VOICES[lang]} if p else None


def synthesise(text: str, lang: str, post=None) -> dict:
    """Voice one line, or return it from the cache. `post` is for tests (a fake HTTP call)."""
    hit = cached_audio(text, lang)
    if hit:
        return {**hit, "cached": True, "characters": 0}
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key and post is None:
        raise RuntimeError("ELEVENLABS_API_KEY is not set in this shell")
    v = VOICES[lang]
    body = {"text": text, "model_id": MODEL, "language_code": lang, "voice_settings": SETTINGS}
    if post is None:
        import httpx

        r = httpx.post(URL.format(voice_id=v["voice_id"]), params={"output_format": OUTPUT_FORMAT},
                       headers={"xi-api-key": key, "accept": "audio/mpeg"}, json=body, timeout=120)
        if r.status_code != 200:
            raise RuntimeError(f"ElevenLabs answered {r.status_code}: {r.text[:200]}")
        audio = r.content
    else:
        audio = post(URL.format(voice_id=v["voice_id"]), body)
    h = text_hash(text, lang)
    cache_dir().mkdir(parents=True, exist_ok=True)
    out = cache_dir() / f"{h}.mp3"
    out.write_bytes(audio)
    usage_log().parent.mkdir(parents=True, exist_ok=True)
    with usage_log().open("a", encoding="utf-8") as f:
        f.write(json.dumps({"at": datetime.now(UAE).isoformat(timespec="seconds"), "lang": lang, "model": MODEL,
                            "voice": v["voice_name"], "characters": len(text), "hash": h}) + "\n")
    return {"hash": h, "path": out, "model": MODEL, **v, "cached": False, "characters": len(text)}


def characters_used() -> int:
    p = usage_log()
    if not p.is_file():
        return 0
    return sum(json.loads(line)["characters"] for line in p.read_text(encoding="utf-8").splitlines() if line.strip())
