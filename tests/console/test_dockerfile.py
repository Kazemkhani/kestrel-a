"""The image holds every folder the server reads at run time, so a deploy cannot ship a route that fails."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NEEDED = ("server/", "engine/", "voice/", "fixtures/farms/", "fixtures/weather/", "cluster/", "web/card/",
          "vendor/", "data/voice/", "data/audio/", "agent/", "dist/site/")


def test_dockerfile_copies_what_the_server_reads():
    text = (ROOT / "server" / "Dockerfile").read_text(encoding="utf-8")
    copied = {line.split()[1] for line in text.splitlines() if line.startswith("COPY ") and "--from" not in line}
    missing = [d for d in NEEDED if d not in copied]
    assert not missing, f"server/Dockerfile does not copy {missing}"
    assert "private/" not in copied, "the private registry never goes into the image"


def test_dockerignore_lets_those_folders_into_the_build():
    allow = {line[2:].strip() for line in (ROOT / ".dockerignore").read_text(encoding="utf-8").splitlines()
             if line.startswith("!/")}
    for d in NEEDED:
        top = d.split("/")[0] + "/"
        assert top in allow, f".dockerignore keeps {top} out of the build"
    assert "**/private/" in (ROOT / ".dockerignore").read_text(encoding="utf-8")


def test_one_image_definition_and_the_deploy_builds_it():
    assert not (ROOT / "Dockerfile").exists(), "server/Dockerfile is the only image definition"
    deploy = (ROOT / "scripts" / "deploy.sh").read_text(encoding="utf-8")
    assert '"-f", "server/Dockerfile"' in deploy
    upload = {line[2:].strip() for line in (ROOT / ".gcloudignore").read_text(encoding="utf-8").splitlines()
              if line.startswith("!/")}
    for d in NEEDED:
        assert d.split("/")[0] + "/" in upload, f".gcloudignore keeps {d} out of the Cloud Build upload"
    text = (ROOT / "server" / "Dockerfile").read_text(encoding="utf-8")
    assert "USER saqi" in text and "--proxy-headers" in text
    assert "ELEVENLABS" not in text.split("# No ElevenLabs")[0] and "SAQI_AGENT_TOKEN_ROUTE" not in text
