"""The token route (development only) hands the browser a signed conversation URL and never
the API key, not even when ElevenLabs echoes the key back in an error. Off unless
SAQI_AGENT_TOKEN_ROUTE=1. No network: httpx is given a mock transport."""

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
    monkeypatch.setenv(agent_server.TOKEN_ROUTE_FLAG, "1")
    agent_server._token_log.clear()
    agent_server._global_log.clear()
    return state


def body_and_headers(r) -> str:
    return r.text + " ".join(f"{k}: {v}" for k, v in r.headers.items())


def test_token_comes_back_and_the_key_does_not(upstream):
    signed = "wss://api.elevenlabs.io/v1/convai/conversation?agent_id=agent_test&conversation_signature=s1"
    upstream["handler"] = lambda req: httpx.Response(200, json={"signed_url": signed})
    r = TestClient(app).get("/api/agent/token")
    assert r.status_code == 200
    assert r.json() == {"signed_url": signed}
    assert FAKE_KEY not in body_and_headers(r)
    assert r.headers["cache-control"] == "no-store"
    sent = upstream["requests"][0]
    assert sent.url.path == "/v1/convai/conversation/get-signed-url"
    assert sent.url.params["agent_id"] == "agent_test"
    assert sent.headers["xi-api-key"] == FAKE_KEY  # the key goes to ElevenLabs, and only there


def test_an_upstream_error_that_echoes_the_key_is_not_passed_on(upstream):
    upstream["handler"] = lambda req: httpx.Response(401, text=f"invalid key {FAKE_KEY}")
    r = TestClient(app).get("/api/agent/token")
    assert r.status_code == 502
    assert FAKE_KEY not in body_and_headers(r)
    assert "401" in r.json()["error"]


def test_no_key_means_no_token_and_no_upstream_call(upstream, monkeypatch):
    monkeypatch.delenv(elevenlabs_api.KEY_ENV)
    upstream["handler"] = lambda req: pytest.fail("must not call ElevenLabs without a key")
    r = TestClient(app).get("/api/agent/token")
    assert r.status_code == 503
    assert TestClient(app).get("/api/agent/config").json()["connect"] == "public"


def test_production_has_no_token_route_even_with_a_key(upstream, monkeypatch):
    monkeypatch.delenv(agent_server.TOKEN_ROUTE_FLAG)
    upstream["handler"] = lambda req: pytest.fail("production never asks ElevenLabs for a token")
    assert TestClient(app).get("/api/agent/token").status_code == 404
    cfg = TestClient(app).get("/api/agent/config").json()
    assert cfg["connect"] == "public" and cfg["agent_id"] == "agent_test" and cfg["voice_ready"] is True


def test_the_global_ceiling_holds_across_many_clients(upstream, monkeypatch):
    monkeypatch.setattr(agent_server, "GLOBAL_TOKENS_PER_WINDOW", 5)
    allowed = [agent_server._allow_token(f"10.0.0.{i}") for i in range(8)]
    assert allowed == [True] * 5 + [False] * 3


def test_the_client_table_stays_bounded(upstream, monkeypatch):
    monkeypatch.setattr(agent_server, "MAX_CLIENTS_TRACKED", 50)
    monkeypatch.setattr(agent_server, "GLOBAL_TOKENS_PER_WINDOW", 10**6)
    for i in range(500):
        agent_server._allow_token(f"client-{i}")
    assert len(agent_server._token_log) == 50
    assert "client-499" in agent_server._token_log and "client-0" not in agent_server._token_log
    # idle clients are dropped once their window has passed
    monkeypatch.setattr(agent_server.time, "monotonic", lambda: 10**9)
    agent_server._allow_token("late")
    assert list(agent_server._token_log) == ["late"]


def test_tokens_are_rate_limited_per_device(upstream):
    upstream["handler"] = lambda req: httpx.Response(200, json={"signed_url": "wss://api.elevenlabs.io/x"})
    c = TestClient(app)
    codes = [c.get("/api/agent/token").status_code for _ in range(agent_server.TOKENS_PER_WINDOW + 1)]
    assert codes[:-1] == [200] * agent_server.TOKENS_PER_WINDOW and codes[-1] == 429


def test_no_route_ever_shows_the_key(upstream):
    upstream["handler"] = lambda req: httpx.Response(200, json={"signed_url": "wss://api.elevenlabs.io/x"})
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
