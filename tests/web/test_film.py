"""The film opens the home page: it is the first thing in <main>, it never loads before it is wanted, and the
server sends both cuts as video/mp4 with range requests (206), uncompressed, so a phone can seek and stream it."""

import re
from pathlib import Path

from fastapi.testclient import TestClient

from server.app import app

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "web" / "index.html"
CUTS = ("/film/saqi-film-16x9.mp4", "/film/saqi-film-9x16.mp4")


def test_the_film_is_the_first_thing_on_the_home_page():
    t = PAGE.read_text(encoding="utf-8")
    main = t[t.index('<main data-test="home">'):]
    first = re.search(r"<section[^>]*>", main).group(0)
    assert 'data-test="film"' in first, first
    film = main[: main.index("</section>")]
    assert 'data-wide="/film/saqi-film-16x9.mp4"' in film and 'data-tall="/film/saqi-film-9x16.mp4"' in film
    video = re.search(r"<video[^>]*>", film).group(0)
    for need in ('preload="none"', "muted", "playsinline", 'src="/film/saqi-film-16x9.mp4"'):
        assert need in video, need
    assert "autoplay" not in video  # the script starts it after load, and never with reduced motion
    assert 'data-test="film-play"' in film and "Play with sound" in film and "شاهِد مع الصوت" in film
    assert re.search(r'<img[^>]+alt="[^"]{20,}"', film), "the poster says what it shows"
    assert '<script src="/s/film.js" defer></script>' in t and 'href="/s/film.css"' in t
    for rel in re.findall(r'(?:src|srcset|data-wide|data-tall)="\s*(/film/[^"\s]+)', film):
        assert (ROOT / "web" / rel.lstrip("/")).is_file(), rel


def test_both_cuts_are_served_as_video_with_range_requests():
    c = TestClient(app)
    for path in CUTS:
        size = (ROOT / "web" / path.lstrip("/")).stat().st_size
        assert size <= 12 * 1024 * 1024, f"{path}: {size} bytes"
        head = c.head(path, headers={"Accept-Encoding": "gzip"})
        assert head.status_code == 200 and head.headers["content-type"] == "video/mp4"
        part = c.get(path, headers={"Range": "bytes=0-1023", "Accept-Encoding": "gzip"})
        assert part.status_code == 206, path
        assert part.headers["content-type"] == "video/mp4"
        assert part.headers["content-range"] == f"bytes 0-1023/{size}"
        assert "content-encoding" not in part.headers  # never gzipped: the range must be the file's own bytes
        assert len(part.content) == 1024
        assert part.content[4:8] == b"ftyp"
