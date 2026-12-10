"""Who may read a farm: stand-ins publicly; a real farm only with its own header token or owner session.

No secret is accepted in a URL except the owner's short-lived, single-use link code, which /card/<farm>
swaps for a cookie before redirecting to the clean address. Real profiles live in a temporary private
registry (SAQI_FARMS_DIR), never in the repository.
"""

from __future__ import annotations

import copy
import json
import logging
import shutil
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from engine import farms
from engine.weather import FIXTURE_DIR, LIVE_DIR, record_name
from server import access
from server.access import (TOKEN_HEADER, UAE, ScrubSecrets, cookie_name, hash_token, issue_link_code,
                           issue_token, scrub)
from server.app import app

STANDIN = json.loads((farms.STANDIN_DIR / "F-00.json").read_text(encoding="utf-8"))
DAY = "2026-12-10"
COORD_KEYS = ("lon", "lat", "point_sent", "grid_point_used", "coordinates", "cells")
Q = {"lang": "en", "date": DAY}


def real_profile(farm_id="F-01", tier=1, location_public=False):
    p = copy.deepcopy(STANDIN)
    p.update(farm_id=farm_id, stand_in=False, fixture=False, label="test farm, not committed", consent_tier=tier)
    p["location"] = dict(p["location"], lon=53.7311, lat=23.0911, location_public=location_public,
                         place_en="a farm in the Mezaira'a cluster")
    return p


@pytest.fixture
def registry(tmp_path, monkeypatch):
    monkeypatch.setenv("SAQI_FARMS_DIR", str(tmp_path))
    monkeypatch.setenv("OFFLINE", "1")
    copies = []
    for fid in ("F-01", "F-02", "F-03"):
        (tmp_path / f"{fid}.json").write_text(json.dumps(real_profile(fid)), encoding="utf-8")
        LIVE_DIR.mkdir(parents=True, exist_ok=True)
        dst = LIVE_DIR / record_name(fid, DAY)
        shutil.copy(FIXTURE_DIR / record_name("F-00", DAY), dst)
        copies.append(dst)
    token = issue_token("F-01")
    yield tmp_path, token
    for d in copies:
        d.unlink(missing_ok=True)


def client():
    return TestClient(app, follow_redirects=False)


def api(farm, headers=None, cookies=None, **extra):
    c = client()
    for k, v in (cookies or {}).items():
        c.cookies.set(k, v)
    return c.get("/api/morning-line", params={"farm": farm, **Q, **extra}, headers=headers or {})


def walk_keys(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield k, v
            yield from walk_keys(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from walk_keys(v)


# ------------------------------------------------------------------ the API


def test_stand_in_is_public():
    r = api("F-00")
    assert r.status_code == 200 and r.json()["stand_in"] is True and r.json()["access"] == "public stand-in"


def test_real_farm_without_a_secret_is_404_like_an_unknown_farm(registry):
    a, b = api("F-01"), api("F-55")
    assert a.status_code == b.status_code == 404
    assert a.json()["detail"].replace("F-01", "F-xx") == b.json()["detail"].replace("F-55", "F-xx")


def test_real_farm_with_its_header_token(registry):
    _, token = registry
    r = api("F-01", headers={TOKEN_HEADER: token})
    assert r.status_code == 200
    j = r.json()
    assert j["stand_in"] is False and j["status"] == "advice" and j["access"] == "farm token"
    assert j["inputs"]["water_ec_ds_per_m"]["value"] == 3.4
    assert "access_tokens" not in r.text and "sha256" not in r.text and token not in r.text


def test_a_token_in_the_query_string_is_never_accepted(registry):
    _, token = registry
    assert api("F-01", key=token).status_code == 404
    assert api("F-01", token=token).status_code == 404


def test_wrong_token_and_another_farms_token_are_404(registry):
    _, token = registry
    issue_token("F-02")
    assert api("F-01", headers={TOKEN_HEADER: "wrong"}).status_code == 404
    assert api("F-02", headers={TOKEN_HEADER: token}).status_code == 404


def test_a_real_farm_with_no_token_issued_is_never_served(registry):
    _, token = registry
    assert api("F-03", headers={TOKEN_HEADER: token}).status_code == 404


def test_expired_token_is_404(registry):
    past = datetime.now(UAE) - timedelta(days=200)
    old = issue_token("F-02", days=180, now=past)
    assert api("F-02", headers={TOKEN_HEADER: old}).status_code == 404


def test_rotation_revokes_the_old_token_and_keep_old_does_not(registry):
    _, first = registry
    second = issue_token("F-01")
    assert api("F-01", headers={TOKEN_HEADER: first}).status_code == 404
    assert api("F-01", headers={TOKEN_HEADER: second}).status_code == 200
    third = issue_token("F-01", rotate=False)
    assert api("F-01", headers={TOKEN_HEADER: second}).status_code == 200
    assert api("F-01", headers={TOKEN_HEADER: third}).status_code == 200


def test_only_hashes_are_stored(registry):
    tmp, token = registry
    code = issue_link_code("F-01")
    stored = (tmp / "F-01.json").read_text(encoding="utf-8")
    assert token not in stored and code not in stored
    assert hash_token(token) in stored and hash_token(code) in stored


def test_issuing_refuses_the_committed_stand_in():
    with pytest.raises(ValueError):
        issue_token("F-00")
    with pytest.raises(ValueError):
        issue_link_code("F-00")


def test_public_stand_in_below_tier_3_hides_location_and_measured_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(farms, "STANDIN_DIR", tmp_path)
    monkeypatch.setenv("OFFLINE", "1")
    p = copy.deepcopy(STANDIN)
    p["consent_tier"] = 1
    p["location"]["location_public"] = False
    (tmp_path / "F-00.json").write_text(json.dumps(p), encoding="utf-8")
    j = api("F-00").json()
    assert j["status"] == "advice"
    for k, _ in walk_keys(j):
        assert k not in COORD_KEYS, k
    measured = [v for k, v in walk_keys(j) if isinstance(v, dict) and v.get("kind") == "measured"]
    assert measured and all(v["value"] is None and "withheld" in v["why_missing"] for v in measured)
    assert "53.7" not in json.dumps(j) and "23.09" not in json.dumps(j)
    assert [x["run_minutes"]["value"] for x in j["lines"]] == [185, 180]
    # the reported run time is not in the slots the spoken line is made from
    assert all(x["current_run_minutes"] is None for x in j["line_slots"]["lines"])


def test_committed_stand_in_is_tier_3_and_public():
    assert STANDIN["consent_tier"] == 3 and STANDIN["location"]["location_public"] is True


# ------------------------------------------------------------------ the card and the owner's link


def test_card_is_404_for_unknown_or_unauthorised_and_has_no_referrer(registry):
    _, token = registry
    r = client().get("/card/F-00")
    assert r.status_code == 200 and r.headers["referrer-policy"] == "no-referrer"
    assert client().get("/card/F-01").status_code == 404
    assert client().get("/card/F-55").status_code == 404
    assert client().get("/card/F-01", params={"key": token}).status_code == 404
    r = client().get("/card/F-01", headers={TOKEN_HEADER: token})
    assert r.status_code == 200 and r.headers["referrer-policy"] == "no-referrer"
    assert r.headers["cache-control"] == "no-store"


def test_card_404_is_one_calm_page_for_every_id_and_the_api_keeps_json(registry):
    _, token = registry
    pages = [client().get("/card/F-55"), client().get("/card/F-01"), client().get("/card/F-01", params={"code": "guess"}),
             client().get("/card/F-01", headers={TOKEN_HEADER: "wrong"}), client().get("/card/not-a-farm")]
    for r in pages:
        assert r.status_code == 404 and r.headers["content-type"].startswith("text/html")
        assert r.headers["referrer-policy"] == "no-referrer" and r.headers["cache-control"] == "no-store"
    assert len({r.text for r in pages}) == 1, "every unknown or unauthorised id gets the same bytes"
    t = pages[0].text
    assert 'data-test="not-found"' in t and '<html lang="en"' in t and "#F7F3EC".lower() in t.lower()
    assert "F-55" not in t and "F-01" not in t and "detail" not in t and token not in t
    assert 'lang="ar"' in t and 'href="/"' in t
    other = client().get("/no-such-page")
    assert other.status_code == 404 and other.text == t
    j = api("F-55")
    assert j.status_code == 404 and j.headers["content-type"].startswith("application/json") and "detail" in j.json()
    assert client().get("/api/agent/tools/get_morning_line", params={"farm": "F-55"}).headers[
        "content-type"].startswith("application/json")


def test_link_code_becomes_a_strict_cookie_and_a_clean_redirect(registry):
    code = issue_link_code("F-01")
    r = client().get("/card/F-01", params={"code": code, "lang": "ar"})
    assert r.status_code == 303
    assert r.headers["location"] == "/card/F-01?lang=ar" and "code" not in r.headers["location"]
    assert r.headers["referrer-policy"] == "no-referrer"
    sc = r.headers["set-cookie"]
    assert sc.startswith(cookie_name("F-01") + "=")
    low = sc.lower()
    assert "httponly" in low and "secure" in low and "samesite=strict" in low and "path=/" in low
    session = sc.split(";")[0].split("=", 1)[1]
    c = client()
    c.cookies.set(cookie_name("F-01"), session)
    page = c.get("/card/F-01", params={"lang": "ar", "date": DAY})
    assert page.status_code == 200 and "?key=" not in page.text and "code=" not in page.text
    assert session not in page.text
    # the same session opens the API, but only for its own farm
    assert api("F-01", cookies={cookie_name("F-01"): session}).json()["access"] == "owner session"
    assert api("F-02", cookies={cookie_name("F-02"): session}).status_code == 404


def test_link_code_works_once(registry):
    code = issue_link_code("F-01")
    assert client().get("/card/F-01", params={"code": code}).status_code == 303
    assert client().get("/card/F-01", params={"code": code}).status_code == 404


def test_expired_or_wrong_link_code_is_404(registry):
    old = issue_link_code("F-01", hours=24, now=datetime.now(UAE) - timedelta(hours=25))
    assert client().get("/card/F-01", params={"code": old}).status_code == 404
    assert client().get("/card/F-01", params={"code": "guess"}).status_code == 404
    assert client().get("/card/F-55", params={"code": "guess"}).status_code == 404
    assert client().get("/card/F-00", params={"code": "guess"}).status_code == 404


def test_language_links_never_carry_a_secret(registry):
    _, token = registry
    page = client().get("/card/F-01", params={"lang": "en"}, headers={TOKEN_HEADER: token}).text
    assert 'href="?lang=ar"' in page and token not in page


# ------------------------------------------------------------------ access logs


def test_log_filter_scrubs_secrets():
    assert scrub("GET /card/F-01?code=abc123&lang=ar") == "GET /card/F-01?code=[removed]&lang=ar"
    assert scrub("/api/morning-line?farm=F-01&key=s3cr3t") == "/api/morning-line?farm=F-01&key=[removed]"
    rec = logging.LogRecord("uvicorn.access", logging.INFO, __file__, 1, '%s - "%s %s HTTP/%s" %d',
                            ("1.2.3.4:5", "GET", "/card/F-01?code=zzz&lang=en", "1.1", 303), None)
    assert ScrubSecrets().filter(rec) is True
    assert "zzz" not in rec.getMessage() and "code=[removed]" in rec.getMessage()


def test_log_filter_is_installed_on_the_access_logger():
    assert any(isinstance(f, ScrubSecrets) for f in logging.getLogger("uvicorn.access").filters)
    assert access.install_log_filter() is None  # idempotent
    assert sum(isinstance(f, ScrubSecrets) for f in logging.getLogger("uvicorn.access").filters) == 1


# ------------------------------------------------------------------ one code, one session, even at once


def _redeem_many(farm, code, n):
    import threading

    from fastapi import HTTPException

    from server.access import redeem_link_code
    barrier, results = threading.Barrier(n), []

    def go():
        barrier.wait()
        try:
            results.append(("ok", redeem_link_code(farm, code)))
        except HTTPException as exc:
            results.append(("404", exc.status_code))
    threads = [threading.Thread(target=go) for _ in range(n)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    return results


def test_concurrent_redemptions_exactly_one_succeeds(registry):
    for _ in range(5):
        code = issue_link_code("F-01")
        results = _redeem_many("F-01", code, 8)
        assert sum(1 for r in results if r[0] == "ok") == 1
        assert sorted(r[1] for r in results if r[0] == "404") == [404] * 7


def test_a_code_spent_after_the_first_check_is_refused_under_the_lock(registry, monkeypatch):
    """Both requests pass the unlocked first look; only the locked check-and-spend decides."""
    from fastapi import HTTPException

    from server import access as acc
    code = issue_link_code("F-01")
    stale = farms.load_farm("F-01")  # still shows the code unused
    acc.redeem_link_code("F-01", code)
    monkeypatch.setattr(acc, "_load", lambda farm_id: stale)
    with pytest.raises(HTTPException) as exc:
        acc.redeem_link_code("F-01", code)
    assert exc.value.status_code == 404
    stored = json.loads((registry[0] / "F-01.json").read_text(encoding="utf-8"))
    assert len(stored["sessions"]) == 1


# ------------------------------------------------------------------ no cache keeps a private farm's answer


def test_private_answers_are_never_cached_and_vary_on_the_credential(registry):
    _, token = registry
    code = issue_link_code("F-01")
    r = client().get("/card/F-01", params={"code": code})
    session = r.headers["set-cookie"].split(";")[0].split("=", 1)[1]
    private = [
        api("F-01", headers={TOKEN_HEADER: token}),
        api("F-01", cookies={cookie_name("F-01"): session}),
        client().get("/card/F-01", headers={TOKEN_HEADER: token}),
    ]
    for r in private:
        assert r.status_code == 200
        assert r.headers["cache-control"] == "no-store"
        assert r.headers["vary"] == f"Cookie, {TOKEN_HEADER}"
    for r in (api("F-00"), client().get("/card/F-00")):
        assert r.status_code == 200
        assert "no-store" not in r.headers.get("cache-control", "")
        assert r.headers["vary"] == f"Cookie, {TOKEN_HEADER}"
