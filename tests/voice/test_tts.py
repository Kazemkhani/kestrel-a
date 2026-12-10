"""Text to speech: cache by text hash, characters logged, key never written; no network in tests."""

import json

import pytest

from voice import tts


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setenv("SAQI_AUDIO_CACHE", str(tmp_path / "cache"))
    monkeypatch.setattr(tts, "usage_log", lambda: tmp_path / "usage.jsonl")
    monkeypatch.setattr(tts, "_committed_index", lambda: {})
    monkeypatch.setenv("ELEVENLABS_API_KEY", "test-key-not-real")
    return tmp_path


def test_one_call_then_the_cache(sandbox):
    calls = []

    def fake_post(url, body):
        calls.append((url, body))
        return b"ID3fake-mp3"

    a = tts.synthesise("Good morning.", "ur", post=fake_post)
    b = tts.synthesise("Good morning.", "ur", post=fake_post)
    assert len(calls) == 1 and a["cached"] is False and b["cached"] is True
    url, body = calls[0]
    assert tts.VOICES["ur"]["voice_id"] in url and body["model_id"] == "eleven_v4" and body["language_code"] == "ur"
    log = [json.loads(x) for x in (sandbox / "usage.jsonl").read_text().splitlines()]
    assert log == [{**log[0], "characters": len("Good morning."), "lang": "ur"}]
    assert "test-key-not-real" not in (sandbox / "usage.jsonl").read_text()
    assert tts.characters_used() == len("Good morning.")


def test_hash_changes_with_text_language_and_voice():
    assert tts.text_hash("a", "ur") != tts.text_hash("b", "ur")
    assert tts.text_hash("a", "ur") != tts.text_hash("a", "bn")


def test_cached_path_refuses_anything_but_a_hash(sandbox):
    assert tts.cached_path("../../etc/passwd") is None
    assert tts.cached_path("") is None


def test_no_key_no_call(sandbox, monkeypatch):
    monkeypatch.delenv("ELEVENLABS_API_KEY")
    with pytest.raises(RuntimeError):
        tts.synthesise("Fresh text.", "ar")


def test_committed_stand_in_audio_is_found_and_served():
    from fastapi.testclient import TestClient

    from server.app import app
    doc = json.loads((tts.ROOT / "data/voice/F-00/2026-12-10.json").read_text(encoding="utf-8"))
    for lang, line in doc["lines"].items():
        assert line["numbers_match"] and line["audio"] and line["text_hash"] == tts.text_hash(line["text"], lang)
        r = TestClient(app).get(f"/api/morning-line/audio/{line['text_hash']}.mp3")
        assert r.status_code == 200 and r.headers["content-type"] == "audio/mpeg"
