"""The cluster map page builds into the site with every file it reads, and carries the words it must show."""

import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "web" / "map" / "index.html"


def load_build():
    spec = importlib.util.spec_from_file_location("saqi_build", ROOT / "scripts" / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_map_page_builds_with_every_file_it_reads(capsys):
    build = load_build()
    tmp_path = ROOT / "var" / "test-build"  # inside the repository (build prints paths relative to it); var/ is ignored
    build.DIST, build.SITE, build.OFFLINE = tmp_path, tmp_path / "site", tmp_path / "offline.html"
    assert build.main() == 0
    assert "BUILD OK" in capsys.readouterr().out
    site = tmp_path / "site"
    page = (site / "map" / "index.html").read_text(encoding="utf-8")
    for rel in re.findall(r'"\.\./(vendor/[^"]+)"', page):
        assert (site / rel).is_file(), rel
    names = re.findall(r'"([a-z]+\.json)"', page)
    assert {"meta.json", "place.json", "vigour.json", "summary.json", "evidence.json", "backgrounds.json"} <= set(names)
    for name in names:
        assert (site / "cluster" / name).is_file(), name
    for year in json.loads((site / "cluster" / "backgrounds.json").read_text())["images"]:
        assert (site / "cluster" / f"background-{year}.png").is_file()
    assert (site / "vendor" / "noto-sans-5.1.1" / "LICENSE").is_file()


def test_map_page_names_its_bundle_and_shows_the_required_words():
    page = " ".join(PAGE.read_text(encoding="utf-8").split())
    assert '<meta name="saqi-bundle" content="cluster/meta.json"' in page
    assert "Palm vigour from Landsat (satellite), not a salt measurement" in page
    assert "Not a service of any government body, the festival or the sponsor" in page
    assert "STAND-IN DATA, NOT A RESULT" in page  # shown only if the bundle is a fixture
    for colour in ("#486E4E", "#9C5E2E", "#193F38", "#f7f3ec", "#193f38"):
        assert colour in page
    assert "Noto Sans" in page
    outside = [u for u in re.findall(r"https?://[^\s\"']+", page) if u != "http://www.w3.org/2000/svg"]
    assert outside == [], "the page must not call any outside address"
