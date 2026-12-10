"""The home page introduces Saqi in English and Arabic and links to the three pages, the code and the line."""

import re
from pathlib import Path

from fastapi.testclient import TestClient

from server.app import app

PAGE = Path(__file__).resolve().parents[2] / "web" / "index.html"


def test_home_page_links_and_lines():
    t = PAGE.read_text(encoding="utf-8")
    flat = " ".join(t.split())
    assert 'data-test="home"' in t and 'data-test="standin-band"' in t
    for href in ('href="/map/"', 'href="/card/F-00"', 'href="/talk"', 'href="https://github.com/Kazemkhani/saqi"'):
        assert href in t, href
    assert "Student prototype for the Tatweer Hackathon, Edition 2." in flat
    assert 'lang="ar" dir="rtl"' in t and "ساقي" in t
    assert "brand/saqi-lockup-bilingual.svg" in t
    # only the GitHub link leaves the site, and it is a link, not something the page loads
    outside = re.findall(r'(?:src|href|url\()="?(https?://[^"\s)]+)', t)
    assert outside == ["https://github.com/Kazemkhani/saqi"]
    c = TestClient(app)
    for font in re.findall(r'url\("([^"]+)"\)', t):
        assert c.get(font).status_code == 200, font
    for rel in re.findall(r'(?:src|href)="(brand/[^"]+)"', t):
        assert (PAGE.parent / rel).is_file(), rel
