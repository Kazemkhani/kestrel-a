"""The agent spec holds no secret and keeps its rules; the /talk page loads only our own files,
shows the stand-in band, and keeps a farm's access token away from ElevenLabs."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from agent import converse, sync
from server.app import app

ROOT = Path(__file__).resolve().parents[2]
WEB_ROOT = ROOT / "web"
AGENT = ROOT / "agent"
SPEC = AGENT / "spec"
SECRET_SHAPES = [
    re.compile(r"sk_[0-9a-f]{32,}"),            # ElevenLabs API key shape
    re.compile("AI" + "za" + r"[0-9A-Za-z_\-]{35}"),  # Google API key shape
    re.compile(r"xi-api-key\"?\s*[:=]\s*\"[^\"]+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]


def spec_files():
    return [p for p in SPEC.rglob("*") if p.is_file()]


def test_spec_files_hold_no_secret():
    files = spec_files() + [AGENT / "sync.py", AGENT / "server.py", AGENT / "web" / "talk.js"]
    assert len(files) >= 7
    real_key = os.environ.get("ELEVENLABS_API_KEY")
    for path in files:
        text = path.read_text(encoding="utf-8")
        for shape in SECRET_SHAPES:
            assert not shape.search(text), f"{path.name}: {shape.pattern}"
        if real_key:
            assert real_key not in text, path.name


def test_the_dry_run_body_holds_no_secret_and_resolves_every_placeholder():
    env = dict(os.environ, ELEVENLABS_API_KEY="fake-key-for-the-dry-run-1")
    out = subprocess.run([sys.executable, "-m", "agent.sync", "--dry-run"], cwd=ROOT, env=env,
                         capture_output=True, text=True, check=True).stdout
    assert "fake-key-for-the-dry-run-1" not in out
    assert out.rstrip().endswith("SYNC DRY RUN: nothing sent")
    body = json.loads(out[: out.rindex("SYNC DRY RUN")])["agent"]
    text = json.dumps(body)
    assert "@prompt.md" not in text and '"_' not in text
    assert body["conversation_config"]["agent"]["prompt"]["tool_ids"] == ["<id of get_morning_line>",
                                                                           "<id of get_farm_history>"]


def test_the_spec_keeps_the_choices_and_the_rules():
    spec = json.loads((SPEC / "agent.json").read_text(encoding="utf-8"))
    cc = spec["conversation_config"]
    auth, limits = spec["platform_settings"]["auth"], spec["platform_settings"]["call_limits"]
    # Public agent behind ElevenLabs' own safeguards: no key on any server.
    assert auth["enable_auth"] is False and auth["require_origin_header"] is True
    assert [a["hostname"] for a in auth["allowlist"]] == ["saqi-web-3vbnfaojgq-ww.a.run.app", "saqi.amirkazemkhani.com", "localhost", "127.0.0.1"]
    assert cc["conversation"]["max_duration_seconds"] == 180
    assert limits == {"agent_concurrency_limit": 2, "daily_limit": 150, "bursting_enabled": False}
    assert not cc["agent"]["prompt"]["llm"].startswith("gemini")
    assert cc["tts"]["model_id"].startswith("eleven_v4")
    assert set(cc["language_presets"]) == {"ur", "hi", "bn", "ml", "ar"}
    voices = {lang: p["overrides"]["tts"]["voice_id"] for lang, p in cc["language_presets"].items()}
    assert voices["ur"] == "UT6USLtoAlXHj5k4sOLY" and voices["bn"] == "eM84FpDatw6DWP4RF1iB"
    assert voices["ml"] == "ZDJM0nlhLoAeknyir3H0" and voices["hi"] == "UT6USLtoAlXHj5k4sOLY"
    assert cc["agent"]["prompt"]["built_in_tools"]["language_detection"]["params"]["system_tool_type"] == \
        "language_detection"
    prompt = (SPEC / "prompt.md").read_text(encoding="utf-8")
    for rule in ("comes from a tool result", "farm card", "not a salt measurement", "medical, legal, chemical",
                 "The owner decides", "machine voice", "{{farm_id}}"):
        assert rule in prompt, rule
    for name in sync.TOOL_NAMES:
        for kind in ("client", "webhook"):
            cfg = json.loads((SPEC / "tools" / f"{name}.{kind}.json").read_text(encoding="utf-8"))
            assert cfg["name"] == name and cfg["type"] == kind
    hook = json.loads((SPEC / "tools" / "get_morning_line.webhook.json").read_text(encoding="utf-8"))
    assert hook["api_schema"]["url"] == "{BASE_URL}/api/agent/tools/get_morning_line"


def test_the_agent_never_gets_the_farm_token():
    js = (AGENT / "web" / "talk.js").read_text(encoding="utf-8")
    start = js.index("var options = {")
    options = js[start: js.index("};", start)]
    assert "farmKey" not in options and "key" not in options.lower()
    assert "dynamicVariables: { farm_id: farm }" in options
    assert js.count('"X-Saqi-Farm-Key"') == 1  # only on the request to our own tool route
    assert "history.replaceState" in js  # the key leaves the address bar
    assert "location.search" not in js  # a key is read from the fragment only, never from the query


def test_talk_page_is_served_with_its_demo_line_and_only_local_files():
    c = TestClient(app)
    r = c.get("/talk")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    html = r.text
    # One small footer line says the farm is the demo farm; no banner over the page (Amir, 16 December 2026).
    assert "Demo farm for the Tatweer Hackathon; today's minutes follow the live weather." in html
    assert "STAND-IN" not in html and "Al Mariah farm" in html
    assert "Student prototype for the Tatweer Hackathon, Edition 2." in " ".join(html.split())
    refs = re.findall(r'(?:src|href)="([^"]+)"', html)
    # Only this site's own files and pages: the talk files, the shared design layer (/s/) and the other pages.
    assert refs and all(ref.startswith("data:") or (ref.startswith("/") and not ref.startswith("//")) for ref in refs), refs
    assert "/s/saqi.css" in refs and "/talk/talk.js" in refs
    css = c.get("/talk/talk.css").text
    for font in re.findall(r'url\("([^"]+)"\)', css):
        assert font.startswith("/card/assets/") and c.get(font).status_code == 200, font
    # The talk files come from agent/web/ through the router. The shared layer (/s/) is checked in web/, its source:
    # the server serves dist/site/ when a build exists, and the units gate (G3) runs before the build gate (G5), so a
    # build left by an earlier run can be older than web/ and answer 404 for a file added since (the flake of
    # 10 December 2026: failed once, passed on the rerun after G5 had rebuilt dist/site/).
    for ref in refs:
        if ref.startswith("/talk/"):
            assert c.get(ref).status_code == 200, ref
        elif ref.startswith("/s/"):
            assert (WEB_ROOT / ref.lstrip("/")).is_file(), ref
    for font in re.findall(r'url\("([^"]+)"\)', (WEB_ROOT / "s" / "saqi.css").read_text(encoding="utf-8")):
        assert font.startswith("/card/assets/") and c.get(font).status_code == 200, font
    assert c.get("/talk/../server/app.py").status_code == 404
    assert c.get("/talk/talk.html").status_code == 404


def test_vendored_files_carry_their_licences_and_are_listed():
    vendor = AGENT / "web" / "vendor"
    libraries = (ROOT / "LIBRARIES.md").read_text(encoding="utf-8")
    for folder in vendor.iterdir():
        assert any(p.name.upper().startswith("LICENSE") for p in folder.iterdir()), folder.name
        name, version = folder.name.rsplit("-", 1)
        assert name in libraries and version in libraries, folder.name


def test_the_conversation_checker_reads_digits_in_every_script():
    assert converse.numbers_in("L1 ৪৫ মিনিট, L2 ٥٠ دقیقه, ൪൫") == [45, 50, 45]
    assert converse.numbers_in("farm F-07 is not available") == []
    assert converse.tool_numbers({"lines": [{"run_minutes": 45}], "date": "2026-12-14"}) >= {45, 2026, 12, 14}


def test_the_production_page_starts_with_the_agent_id_and_never_calls_the_token_route(monkeypatch):
    """In a real browser: every request goes to the app in process; the voice library is replaced by
    a recorder, so nothing reaches ElevenLabs. Production config: no token flag (and a key present,
    to show the flag alone decides)."""
    from playwright.sync_api import sync_playwright

    monkeypatch.delenv("SAQI_AGENT_TOKEN_ROUTE", raising=False)
    monkeypatch.setenv("ELEVENLABS_API_KEY", "fake-key-the-page-must-never-use-1")
    c = TestClient(app)
    asked = []

    def serve(route):
        path = route.request.url.split("saqi.test", 1)[1]
        asked.append(path)
        if path.startswith("/talk/vendor/elevenlabs-client"):
            return route.fulfill(status=200, content_type="text/javascript", body="""
              window.ElevenLabsClient = { Conversation: { startSession: function (o) {
                window.__session = { agentId: o.agentId || null, signed: o.signedUrl || o.conversationToken || null,
                                     connection: o.connectionType,
                                     variables: o.dynamicVariables, tools: Object.keys(o.clientTools) };
                return Promise.resolve({ endSession: function () {} }); } } };""")
        r = c.get(path)
        route.fulfill(status=r.status_code, body=r.content, content_type=r.headers.get("content-type", "text/plain"))

    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chromium")
        page = browser.new_page()
        page.add_init_script("""Object.defineProperty(navigator, "mediaDevices", { value: {
            getUserMedia: async () => ({ getTracks: () => [{ stop() {} }] }) } });""")
        page.route("**/*", lambda route: serve(route) if "saqi.test" in route.request.url else route.abort())
        page.goto("http://saqi.test/talk", wait_until="networkidle")
        page.click("#talk")
        page.wait_for_function("window.__session !== undefined", timeout=10000)
        session = page.evaluate("window.__session")
        browser.close()
    assert session["agentId"] == json.loads((SPEC / "agent-id.json").read_text())["agent_id"]
    assert session["signed"] is None and session["connection"] == "websocket"
    assert session["variables"] == {"farm_id": "F-00"}
    assert sorted(session["tools"]) == ["get_farm_history", "get_morning_line"]
    assert "/api/agent/config" in asked
    assert not any(p.startswith("/api/agent/token") for p in asked), asked
