from fastapi.testclient import TestClient

from server.app import app


def test_healthz_answers_ok():
    r = TestClient(app).get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"ok": True}
