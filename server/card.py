"""The farm card: one page for the owner at /card/<farm>, in English (?lang=en) or Arabic (?lang=ar),
on a phone or printed on one A4 page.

Four parts: (1) the farm's palm vigour since the 1980s, drawn from the Mezaira'a cluster bundle that the
map uses (cluster/vigour.json, made by engine/cluster.py), each map square labelled Steady, Slipping or
Lost; (2) this week's water, given against needed (engine/morning.py week_view); (3) the well reading in
plain words, with FAO Paper 29's own band words (engine/constants.json); (4) what the satellite can and
cannot show. Every sentence lives in web/card/strings.<lang>.json; numbers come from the bundle or the
calculator, never typed here.

Access is the same as /api/morning-line (server/access.py): a stand-in is public; a real farm needs its
farm token (header X-Saqi-Farm-Key) or the owner's session cookie, which the owner's single-use private
link (?code=) sets before redirecting to the clean address. Otherwise the one 404.
"""

from __future__ import annotations

import html
import json
import re
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

from engine.morning import load_constants, week_view
from server.morning_api import private_headers
from engine.weather import UAE, WeatherUnavailable, get_weather
from server.access import TOKEN_HEADER, authorise, cookie_args, cookie_name, may_show, redeem_link_code

ROOT = Path(__file__).resolve().parents[1]
CARD = ROOT / "web" / "card"
CLUSTER = ROOT / "cluster"
STATES = ("steady", "slipping", "lost", "not_enough_data")
STATE_COLOURS = {"steady": "#486E4E", "slipping": "#9C5E2E", "lost": "#193F38", "not_enough_data": "#4a5a55"}
MONTHS_AR = ("يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو", "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر",
             "ديسمبر")
ASSETS = {
    "card.css": (CARD / "card.css", "text/css"),
    "noto-sans-400.woff2": (ROOT / "vendor/noto-sans-5.1.1/noto-sans-latin-400-normal.woff2", "font/woff2"),
    "noto-sans-500.woff2": (ROOT / "vendor/noto-sans-5.1.1/noto-sans-latin-500-normal.woff2", "font/woff2"),
    "noto-sans-700.woff2": (ROOT / "vendor/noto-sans-5.1.1/noto-sans-latin-700-normal.woff2", "font/woff2"),
    "noto-sans-arabic-400.woff2": (ROOT / "vendor/noto-sans-arabic-5.1.1/noto-sans-arabic-arabic-400-normal.woff2",
                                   "font/woff2"),
    "noto-sans-arabic-600.woff2": (ROOT / "vendor/noto-sans-arabic-5.1.1/noto-sans-arabic-arabic-600-normal.woff2",
                                   "font/woff2"),
    # The display face for headlines on every page (docs/DESIGN.md): Baloo Bhaijaan 2, Latin and Arabic.
    **{f"display-{script}-{weight}.woff2": (
        ROOT / f"vendor/baloo-bhaijaan-2-5.3.1/baloo-bhaijaan-2-{script}-{weight}-normal.woff2", "font/woff2")
       for script in ("latin", "arabic") for weight in (700, 800)},
}

router = APIRouter()


NUMBERED = re.compile(r"^([0-9\u0660-\u0669]+)\.\s*(.+)$", re.S)


def heading(title: str) -> str:
    """A part's heading: its number as a large numeral on screen, kept as "1." in print and for screen readers."""
    m = NUMBERED.match(title)
    if not m:
        return f"<h2>{esc(title)}</h2>"
    return f'<h2><span class="no">{esc(m.group(1))}<span class="dot">.</span></span> <span class="t">{esc(m.group(2))}</span></h2>'


# Part 4's three sentences, each with its own drawn sign: what the satellite shows, what it cannot, who knows why.
S4_SIGNS = (
    '<svg viewBox="0 0 48 48" aria-hidden="true"><path d="M4 24s8-12 20-12 20 12 20 12-8 12-20 12S4 24 4 24z" fill="none" stroke="#F7F3EC" stroke-width="3"/><circle cx="24" cy="24" r="6" fill="#CA824B"/></svg>',
    '<svg viewBox="0 0 48 48" aria-hidden="true"><path d="M24 6c6 9 13 15 13 23a13 13 0 0 1-26 0c0-8 7-14 13-23z" fill="none" stroke="#F7F3EC" stroke-width="3"/><path d="M9 39 39 9" stroke="#CA824B" stroke-width="3.5" stroke-linecap="round"/></svg>',
    '<svg viewBox="0 0 48 48" aria-hidden="true"><circle cx="24" cy="15" r="7" fill="#CA824B"/><path d="M10 42c1-9 7-14 14-14s13 5 14 14" fill="none" stroke="#F7F3EC" stroke-width="3" stroke-linecap="round"/></svg>',
)


@lru_cache(maxsize=None)
def strings(lang: str) -> dict:
    return json.loads((CARD / f"strings.{lang}.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def cluster() -> tuple[dict, dict]:
    vig = json.loads((CLUSTER / "vigour.json").read_text(encoding="utf-8"))
    meta = json.loads((CLUSTER / "meta.json").read_text(encoding="utf-8"))
    return vig, meta


def esc(x) -> str:
    return html.escape(str(x), quote=True)


def fmt_date(d: date, lang: str) -> str:
    if lang == "ar":
        return f"{d.day} {MONTHS_AR[d.month - 1]} {d.year}"
    return f"{d.day} {d.strftime('%B')} {d.year}"


def fmt_int(n: float) -> str:
    return f"{int(round(n)):,}"


# ---------------------------------------------------------------- section 1: the vigour chart


def chart_svg(plots: list[dict], vig: dict, s: dict) -> tuple[str, int]:
    years = vig["bare_sand_level"]["years"]
    bare = vig["bare_sand_level"]["values"]
    first = min(y for p in plots for y, v in zip(p["series"]["years"], p["series"]["values"]) if v is not None)
    last = max(years)
    vals = [v for p in plots for v in p["series"]["values"] if v is not None] + [b for b in bare if b is not None]
    ymax = max(0.3, (int(max(vals) * 10) + 1) / 10)
    W, H, L, R, T, B = 640, 230, 44, 12, 10, 28
    x = lambda y: L + (y - first) / (last - first) * (W - L - R)  # noqa: E731
    yv = lambda v: T + (1 - v / ymax) * (H - T - B)  # noqa: E731
    out = [f'<svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(s["s1_title"].format(first_year=first))}">']
    # bare sand band
    pts = [(y, b) for y, b in zip(years, bare) if b is not None and y >= first]
    if pts:
        poly = " ".join(f"{x(y):.1f},{yv(b):.1f}" for y, b in pts)
        out.append(f'<polygon points="{x(pts[0][0]):.1f},{yv(0):.1f} {poly} {x(pts[-1][0]):.1f},{yv(0):.1f}" '
                   f'fill="#d9d1c3" opacity="0.8"/>')
    for i in range(0, int(round(ymax * 10)) + 1):
        v = i / 10
        out.append(f'<line x1="{L}" x2="{W - R}" y1="{yv(v):.1f}" y2="{yv(v):.1f}" stroke="#d9d1c3" stroke-width="0.6"/>')
        out.append(f'<text x="{L - 6}" y="{yv(v) + 4:.1f}" font-size="11" text-anchor="end" fill="#4a5a55">{v:.1f}</text>')
    for y in range(first + (5 - first % 5) % 5, last + 1, 5):
        out.append(f'<text x="{x(y):.1f}" y="{H - 8}" font-size="11" text-anchor="middle" fill="#4a5a55">{y}</text>')
    out.append(f'<text class="axis" x="{L}" y="{T + 2}" font-size="10" fill="#4a5a55" dy="-1">{esc(s["axis_vigour"])}</text>')
    for p in plots:
        st = p["label"]["state"]
        seg, path = [], []
        for y, v in zip(p["series"]["years"], p["series"]["values"]):
            if v is None:
                if seg:
                    path.append(seg)
                seg = []
            else:
                seg.append(f"{x(y):.1f},{yv(v):.1f}")
        if seg:
            path.append(seg)
        for sgm in path:
            out.append(f'<polyline points="{" ".join(sgm)}" fill="none" stroke="{STATE_COLOURS[st]}" '
                       f'stroke-width="1.8" stroke-linejoin="round" {"stroke-dasharray=\"4 3\"" if st == "lost" else ""}/>')
    out.append("</svg>")
    return "".join(out), first


def palms_summary(cells: list[dict], s: dict) -> str:
    """The squares in one sentence for the owner: how many slip (and since when), how many are lost or steady."""
    parts = []
    for st in ("slipping", "lost", "steady", "not_enough_data"):
        mine = [p for p in cells if p["label"]["state"] == st]
        if not mine:
            continue
        years = sorted({p["label"]["since_year"] for p in mine if p["label"].get("since_year")})
        since = "" if st != "slipping" or not years else " " + s["since"].format(
            year=str(years[0]) if len(years) == 1 else s["years_span"].format(a=years[0], b=years[-1]))
        parts.append(s["sum_" + st].format(n=len(mine)) + since)
    return s["s1_summary"].format(total=len(cells), parts=s["list_sep"].join(parts))


def section_palms(profile: dict, show_location: bool, s: dict) -> str:
    vig, _ = cluster()
    by_id = {p["plot_id"]: p for p in vig["plots"]}
    cells = [by_id[c] for c in (profile.get("cells") or []) if c in by_id]
    if show_location and cells:
        svg, first = chart_svg(cells, vig, s)
        items = []
        for p in cells:
            st = p["label"]["state"]
            since = (" " + esc(s["since"].format(year=p["label"]["since_year"]))) if p["label"].get("since_year") else ""
            items.append(f'<li><span class="swatch" style="background:{STATE_COLOURS[st]}"></span>'
                         f'{esc(s["part_row"].format(cell=p["plot_id"]))} <span class="chip {st}">'
                         f'{esc(s["state_" + st])}</span>{since}</li>')
        body = (f'<p class="big" data-test="card-palms-summary">{esc(palms_summary(cells, s))}</p>'
                f'{svg}<ul class="parts" data-test="card-parts">{"".join(items)}</ul>'
                f'<p class="note">{esc(s["s1_caption"])}</p>')
    else:
        counts = {st: sum(1 for p in vig["plots"] if p["label"]["state"] == st) for st in STATES}
        first = vig["bare_sand_level"]["years"][0]
        body = f'<p>{esc(s["s1_hidden"].format(steady=counts["steady"], slipping=counts["slipping"], lost=counts["lost"], ned=counts["not_enough_data"]))}</p>'
    return (f'<section data-test="card-palms">{heading(s["s1_title"].format(first_year=first))}'
            f'<p class="sat">{esc(s["s1_sub"])}</p>{body}</section>')


# ---------------------------------------------------------------- section 2: water this week


def water_plan(m: dict, show_measured: bool, s: dict, flush_day: str) -> str:
    """The week in one sentence: the longest line's daily minutes (against its usual minutes, when the
    viewer may see measured farm data) and the flush day with that line's extra minutes."""
    lid = m["outputs"]["run_minutes"]["line_id"]
    line = next(x for x in m["lines"] if x["line_id"] == lid)
    run = line["run_minutes"]["value"]
    cur = (line.get("current_run_minutes") or {}).get("value")
    cmp = ""
    if show_measured and isinstance(cur, (int, float)):
        d = int(round(cur - run))
        cmp = (s["cmp_shorter"].format(d=d) if d > 0 else
               s["cmp_longer"].format(d=-d) if d < 0 else s["cmp_same"])
    return s["plan"].format(run=run, n=line.get("n", lid), cmp=cmp, flush_day=flush_day,
                            flush=line["flush_minutes"]["value"])


def section_water(view: dict | None, reason: str | None, show_measured: bool, s: dict, lang: str) -> str:
    head = f'<section data-test="card-water">{heading(s["s2_title"])}'
    if view is None or view.get("status") != "advice":
        why = reason or (view or {}).get("refusal", {}).get("reason", "")
        return head + f'<p>{esc(s["no_advice"].format(reason=why))}</p></section>'
    m = view["morning"]
    names = json.loads((ROOT / "voice/templates" / f"{lang}.json").read_text(encoding="utf-8"))["day_names"]
    fd = date.fromisoformat(m["flush"]["day"])
    wk = view["week"]
    parts = [f'<p class="note">{esc(s["s2_week"].format(start=fmt_date(date.fromisoformat(wk[0]), lang), end=fmt_date(date.fromisoformat(wk[-1]), lang), flush_day=names[fd.weekday()]))}</p>']
    parts.append(f'<p class="big" data-test="card-water-plan">{esc(water_plan(m, show_measured, s, names[fd.weekday()]))}</p>')
    nc, nf = view["needed_crop_l_per_palm"], view["needed_flush_l_per_palm"]
    parts.append(f'<p><span class="big">{esc(s["needed"].format(crop=fmt_int(nc["value"]), flush=fmt_int(nf["value"])))}</span>'
                 f' <span class="est">{esc(s["estimate"])} {esc(s["est_needed"])}</span></p>')
    g = view["given_now_l_per_palm"]
    if show_measured and g["value"] is not None:
        parts.append(f'<p><span class="big">{esc(s["given"].format(given=fmt_int(g["value"])))}</span>'
                     f' <span class="est">{esc(s["estimate"])} {esc(s["est_given"])}</span></p>')
    elif show_measured:
        parts.append(f'<p>{esc(s["given_missing"].format(why=g["why_missing"]))}</p>')
    a = view["advised_l_per_palm"]
    vs = ""
    if show_measured and g["value"] is not None and a["value"] != g["value"]:
        key = "vs_less" if a["value"] < g["value"] else "vs_more"
        vs = " " + s[key].format(d=fmt_int(abs(a["value"] - g["value"])))
    parts.append(f'<p>{esc(s["advised"].format(advised=fmt_int(a["value"])) + vs)}'
                 f' <span class="est">{esc(s["estimate"])} {esc(s["est_advised"])}</span></p>')
    return head + '<div class="nums">' + "".join(parts) + "</div></section>"


# ---------------------------------------------------------------- section 3: the well reading


def yield_range(ecw: float, c: dict, s: dict) -> str:
    row = c["soil_ec_threshold_date_palm"]["table_row"]
    ws, ys = row["ecw"], row["yield_potential_percent"]
    if ecw <= ws[0]:
        return s["range_100"]
    for i in range(1, len(ws)):
        if ecw <= ws[i]:
            return s["range_between"].format(low=ys[i], high=ys[i - 1])
    return s["range_beyond"]


def band_key(ecw: float, c: dict) -> str:
    for b, key in zip(c["water_quality_bands"]["bands"], ("band_none", "band_slight", "band_severe")):
        if b["upto"] is None or ecw < b["upto"] or (b.get("inclusive") and ecw <= b["upto"]):
            return key
    return "band_severe"


def section_well(profile: dict, day: date, show_measured: bool, s: dict, lang: str) -> str:
    head = f'<section data-test="card-well">{heading(s["s3_title"])}'
    if not show_measured:
        return head + f'<p>{esc(s["s1_hidden"].split(".")[0])}.</p></section>'
    c = load_constants()["constants"]
    rs = [r for r in profile.get("well_readings") or [] if r.get("date") and date.fromisoformat(r["date"]) <= day]
    r = max(rs, key=lambda x: x["date"]) if rs else None
    if r is None or not isinstance(r.get("ec_ds_per_m"), (int, float)) or r.get("above_pen_range"):
        return head + f'<p>{esc(s["no_reading"])}</p></section>'
    d = date.fromisoformat(r["date"])
    ecw = r["ec_ds_per_m"]
    role = s["role_standin"] if profile.get("stand_in") else r.get("by_role", "a teammate")
    measured = s["measured_by"].format(date=fmt_date(d, lang), role=role)
    max_age = c["well_reading_max_age_days"]["value"]
    ecw100 = c["soil_ec_threshold_date_palm"]["table_row"]["ecw"][0]
    return head + (
        f'<p class="big">{esc(s["reading"].format(ec=ecw, measured=measured))}</p>'
        f'<p>{esc(s["band_words"].format(band=s[band_key(ecw, c)]))}</p>'
        f'<p>{esc(s["palm_words"].format(ecw100=ecw100, range=yield_range(ecw, c, s)))}</p>'
        + (f'<p class="both-true" data-test="card-well-both">{esc(s["both_true"])}</p>'
           if band_key(ecw, c) != "band_none" and yield_range(ecw, c, s) != s["range_beyond"] else "") +
        f'<p class="note">{esc(s["next_reading"].format(date=fmt_date(d + timedelta(days=max_age), lang)))}</p></section>')


# ---------------------------------------------------------------- the page


def render_card(profile: dict, access: str, lang: str, day: date) -> str:
    s = strings(lang)
    show_location, show_measured = may_show(profile, access)
    reason = None
    view = None
    loc = profile.get("location") or {}
    try:
        w = get_weather(profile["farm_id"], loc["lon"], loc["lat"], day)
        view = week_view(profile, w, load_constants(), day)
    except (WeatherUnavailable, KeyError, TypeError) as exc:
        reason = str(exc) if isinstance(exc, WeatherUnavailable) else "the farm has no location"
    _, meta = cluster()
    place = loc.get("place_ar" if lang == "ar" else "place_en") or ""
    other = "en" if lang == "ar" else "ar"
    keyq = ""  # a secret never travels in a link
    symbol = (CARD / "saqi-symbol.svg").read_text(encoding="utf-8").replace("<svg ", '<svg aria-hidden="true" ', 1)
    def both(key: str) -> str:
        """The page's own language first; on the Arabic page the English required line sits on its own line below,
        never wrapped into the Arabic sentence."""
        en = s.get(key + "_en")
        own = f'<span class="own">{esc(s[key])}</span>'
        return own + (f'<span lang="en" dir="ltr" class="en">{esc(en)}</span>' if en else "")

    # A demo farm says so once, small, in the footer (Amir, 16 December 2026): no banner over the page.
    demo = f'<p class="demo" data-test="demo-note">{both("demo_note")}</p>' if profile.get("fixture") else ""
    farm_name = (profile.get("display_name") or {}).get(lang) or s["farm_code"].format(farm=profile["farm_id"])
    machine = (f'<p class="machine" data-test="machine-label">{both("machine_label")}</p>'
               if s.get("machine_translated") else "")
    credits = [src["credit_line"] for src in meta.get("sources", []) if src.get("credit_line")]
    credits += ["Weather data by Open-Meteo.com (CC BY 4.0)", s["method_credit"]]
    title = f'{s["title"]}: {farm_name}'
    about_items = "".join(f"<li>{esc(x)}</li>" for x in (
        [s["demo_note"]] if profile.get("fixture") else []) + [s["s1_sub"], s["s4_3"]]
        + ([s["machine_label"] + "."] if s.get("machine_translated") else []) + [s["advises"], s["footer"]])
    head = (f'<header class="site-head"><a class="home" href="/?lang={lang}" aria-label="Saqi home">'
            f'<img src="/brand/saqi-lockup-bilingual.svg" alt="Saqi, ساقي" width="168" height="51"></a>'
            f'<nav aria-label="Saqi"><a href="/map/?lang={lang}">{esc(s["nav_map"])}</a>'
            f'<a href="/talk?lang={lang}">{esc(s["nav_talk"])}</a></nav>'
            f'<a class="chip-btn" href="?lang={other}{keyq}" lang="{other}" data-test="card-other-lang">{esc(s["other_lang"])}</a>'
            f'<button type="button" class="chip-btn" data-about>{esc(s["about"])}</button></header>')
    about = (f'<dialog class="about" id="about" aria-labelledby="about-title"><div class="about-in">'
             f'<div class="about-head"><h2 id="about-title">{esc(s["about_title"])}</h2>'
             f'<button type="button" class="chip-btn" data-close>{esc(s["close"])}</button></div>'
             f'<ul>{about_items}</ul><div class="sources" lang="en" dir="ltr">'
             f'{"".join(f"<p>{esc(x)}</p>" for x in credits)}</div></div></dialog>')
    return f"""<!doctype html>
<html lang="{lang}" dir="{s['dir']}"><head><meta charset="utf-8"><meta name="saqi-lang" content="server">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="referrer" content="no-referrer"><meta name="robots" content="noindex"><meta name="theme-color" content="#f7f3ec">
<meta name="saqi-bundle" content="{'/data/meta.json' if profile.get('fixture') else '/cluster/meta.json'}">
<title>{esc(title)}</title><link rel="icon" href="data:,">
<script>document.documentElement.className += " js";</script>
<link rel="stylesheet" href="/s/saqi.css"><link rel="stylesheet" href="/card/assets/card.css"></head>
<body>{head}
<main data-test="farm-card">
<div class="card-head"><header class="top"><div class="brand">{symbol}<h1>{esc(s['title'])}</h1></div>
<nav class="langs no-print" aria-label="Print"><button type="button" class="chip-btn" onclick="window.print()">{esc(s['print'])}</button></nav></header>
<p class="farm-line" data-test="farm-name">{esc(s['farm_line'].format(farm=farm_name, place=place, date=fmt_date(day, lang)))}</p></div>
{section_palms(profile, show_location, s)}
{section_water(view, reason, show_measured, s, lang)}
{section_well(profile, day, show_measured, s, lang)}
<section data-test="card-satellite">{heading(s['s4_title'])}<ol class="s4">{''.join(f'<li>{sign}<span>{esc(s[k])}</span></li>' for sign, k in zip(S4_SIGNS, ('s4_1', 's4_2', 's4_3')))}</ol></section>
<footer><p class="advises">{esc(s['advises'])}</p>{demo}{machine}<p class="both">{both('footer')}</p>
<div class="print-only"><p>{esc(s['credits_title'])}:</p><ul>{''.join(f'<li>{esc(x)}</li>' for x in credits)}</ul></div>
<p class="no-print"><button type="button" class="chip-btn" data-about>{esc(s['about_title'])}</button></p></footer>
</main>{about}<script src="/s/saqi.js" defer></script></body></html>
"""


@router.get("/card/assets/{name}")
def card_asset(name: str):
    if name not in ASSETS:
        raise HTTPException(404, "no such asset")
    path, mime = ASSETS[name]
    return FileResponse(path, media_type=mime, headers={"Cache-Control": "public, max-age=86400"})


PAGE_HEADERS = {"Referrer-Policy": "no-referrer", "X-Content-Type-Options": "nosniff"}


@router.get("/card/{farm}", response_class=HTMLResponse)
def farm_card(request: Request, farm: str, lang: str = Query("en"), date_: str | None = Query(None, alias="date"),
              code: str | None = Query(None), header_key: str | None = Header(None, alias=TOKEN_HEADER)):
    if lang not in ("en", "ar"):
        raise HTTPException(422, "lang must be en or ar")
    if code is not None:
        # The owner's private link: spend the single-use code, set the farm's session cookie, and send the
        # browser to the clean address, so the code stays in no history, log or Referer.
        session = redeem_link_code(farm, code)
        clean = f"/card/{farm}?lang={lang}" + (f"&date={date_}" if date_ else "")
        r = RedirectResponse(clean, status_code=303, headers={**PAGE_HEADERS, "Cache-Control": "no-store"})
        r.set_cookie(**cookie_args(farm, session))
        return r
    profile, access = authorise(farm, token=header_key, session=request.cookies.get(cookie_name(farm)))
    try:
        day = date.fromisoformat(date_) if date_ else datetime.now(UAE).date()
    except ValueError:
        raise HTTPException(422, "date must be YYYY-MM-DD") from None
    page = render_card(profile, access, lang, day)
    headers = {**PAGE_HEADERS, **private_headers(access)}
    return HTMLResponse(page, headers=headers)
