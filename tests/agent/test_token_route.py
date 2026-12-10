"""The token route hands the browser a short-lived conversation token and never the API key, not
even when ElevenLabs echoes the key back in an error. No network: httpx is given a mock transport."""

import httpx
import pytest
from fastapi.testclient import TestClient

from agent import elevenlabs_api
from agent import server as agent_server
from server.app import app

FAKE_KEY = "fake-elevenlabs-key-for-tests-only-7"  # never a real key


@pytest.fixture
def upstream(monkeypatch):
    """Route every httpx.AsyncClient call made by elevenlabs_api to a handler the test sets."""
    state = {"handler": None, "requests": []}
    real = httpx.AsyncClient

    def fake_client(*args, **kwargs):
        def handle(request):
            state["requests"].append(request)
            return state["handler"](request)
        kwargs["transport"] = httpx.MockTransport(handle)
        return real(*args, **kwargs)

    monkeypatch.setattr(elevenlabs_api.httpx, "AsyncClient", fake_client)
    monkeypatch.setenv(elevenlabs_api.KEY_ENV, FAKE_KEY)
    monkeypatch.setenv("SAQI_AGENT_ID", "agent_test")
    agent_server._token_log.clear()
    return state


def body_and_headers(r) -> str:
    return r.text + " ".join(f"{k}: {v}" for k, v in r.headers.items())


def test_token_comes_back_and_the_key_does_not(upstream):
    upstream["handler"] = lambda req: httpx.Response(200, json={"token": "tok-short-lived", "conversation_id": "c1"})
    r = TestClient(app).get("/api/agent/token")
    assert r.status_code == 200
    assert r.json() == {"token": "tok-short-lived"}
    assert FAKE_KEY not in body_and_headers(r)
    assert r.headers["cache-control"] == "no-store"
    sent = upstream["requests"][0]
    assert sent.url.path == "/v1/convai/conversation/token"
    assert sent.url.params["agent_id"] == "agent_test"
    assert sent.headers["xi-api-key"] == FAKE_KEY  # the key goes to ElevenLabs, and only there


def test_an_upstream_error_that_echoes_the_key_is_not_passed_on(upstream):
    upstream["handler"] = lambda req: httpx.Response(401, text=f"invalid key {FAKE_KEY}")
    r = TestClient(app).get("/api/agent/token")
    assert r.status_code == 502
    assert FAKE_KEY not in body_and_headers(r)
    assert "401" in r.json()["error"]


def test_no_key_means_no_voice_and_no_upstream_call(upstream, monkeypatch):
    monkeypatch.delenv(elevenlabs_api.KEY_ENV)
    upstream["handler"] = lambda req: pytest.fail("must not call ElevenLabs without a key")
    r = TestClient(app).get("/api/agent/token")
    assert r.status_code == 503
    assert TestClient(app).get("/api/agent/config").json()["voice_ready"] is False


def test_tokens_are_rate_limited_per_device(upstream):
    upstream["handler"] = lambda req: httpx.Response(200, json={"token": "t", "conversation_id": "c"})
    c = TestClient(app)
    codes = [c.get("/api/agent/token").status_code for _ in range(agent_server.TOKENS_PER_WINDOW + 1)]
    assert codes[:-1] == [200] * agent_server.TOKENS_PER_WINDOW and codes[-1] == 429


def test_no_route_ever_shows_the_key(upstream):
    upstream["handler"] = lambda req: httpx.Response(200, json={"token": "t", "conversation_id": "c"})
    c = TestClient(app)
    for path in ("/api/agent/config", "/talk", "/talk/talk.js", "/api/agent/tools/get_morning_line",
                 "/api/agent/tools/get_farm_history", "/api/agent/stub/morning-line", "/api/agent/token"):
        assert FAKE_KEY not in body_and_headers(c.get(path)), path


def test_the_api_client_cleans_the_key_out_of_its_errors(monkeypatch):
    monkeypatch.setenv(elevenlabs_api.KEY_ENV, FAKE_KEY)
    monkeypatch.setattr(elevenlabs_api.httpx, "request",
                        lambda *a, **k: httpx.Response(400, text=f"bad {FAKE_KEY}"))
    with pytest.raises(elevenlabs_api.ElevenLabsError) as exc:
        elevenlabs_api.request("GET", "/v1/convai/agents")
    assert FAKE_KEY not in str(exc.value)
