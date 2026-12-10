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
    assert spec["platform_settings"]["auth"]["enable_auth"] is True  # private agent: token needed
    assert not cc["agent"]["prompt"]["llm"].startswith("gemini")
    assert cc["tts"]["model_id"].startswith("eleven_v4")
    assert set(cc["language_presets"]) == {"ur", "bn", "ml", "ar"}
    voices = {lang: p["overrides"]["tts"]["voice_id"] for lang, p in cc["language_presets"].items()}
    assert voices["ur"] == "UT6USLtoAlXHj5k4sOLY" and voices["bn"] == "eM84FpDatw6DWP4RF1iB"
    assert voices["ml"] == "ZDJM0nlhLoAeknyir3H0"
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
    assert "farmKey" not in options and "key" not in options.lower().replace("conversationtoken", "")
    assert "dynamicVariables: { farm_id: farm }" in options
    assert js.count('"X-Saqi-Farm-Key"') == 1  # only on the request to our own tool route
    assert "history.replaceState" in js  # the key leaves the address bar
    assert "location.search" not in js  # a key is read from the fragment only, never from the query


def test_talk_page_is_served_with_its_band_and_only_local_files():
    c = TestClient(app)
    r = c.get("/talk")
    assert r.status_code == 200 and "text/html" in r.headers["content-type"]
    html = r.text
    assert "STAND-IN DATA, NOT A RESULT" in html
    assert "Student prototype for the Tatweer Hackathon, Edition 2." in " ".join(html.split())
    refs = re.findall(r'(?:src|href)="([^"]+)"', html)
    assert refs and all(ref.startswith("/talk/") or ref.startswith("data:") for ref in refs), refs
    for ref in refs:
        if ref.startswith("/talk/"):
            assert c.get(ref).status_code == 200, ref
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
