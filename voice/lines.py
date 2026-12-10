"""The spoken morning line: the calculator's line_slots, filled into a template per language.

Numbers and day names are filled in by code, never by a language model. After filling, the digits in
the text are compared with the numbers the slots say should be there; a line whose numbers differ is
discarded (numbers_match false, text null). Templates: voice/templates/<lang>.json. A template marked
machine_translated is never sent to a real worker (03-PRODUCT-SAQI.md section 8).
"""

from __future__ import annotations

import json
import re
from collections import Counter
from functools import lru_cache
from pathlib import Path

TEMPLATES = Path(__file__).resolve().parent / "templates"
LANGS = ("ur", "hi", "bn", "ml", "ar", "en")
MACHINE_LABEL_EN = "Machine translated, not yet checked by a native speaker"
MACHINE_LABEL_AR = "ترجمة آلية، لم يراجعها متحدث أصلي بعد"
_LOCAL_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹০১২৩৪৫৬৭৮৯൦൧൨൩൪൫൬൭൮൯०१२३४५६७८९",
                              "0123456789" * 5)


@lru_cache(maxsize=None)
def template(lang: str) -> dict:
    if lang not in LANGS:
        raise ValueError(f"lang must be one of {LANGS}")
    return json.loads((TEMPLATES / f"{lang}.json").read_text(encoding="utf-8"))


def digits_in(text: str) -> list[int]:
    """Every run of digits in the text, local digits converted to ASCII first."""
    return [int(x) for x in re.findall(r"\d+", text.translate(_LOCAL_DIGITS))]


def _arabic_counted_noun(text: str) -> str:
    # Arabic counts 3 to 10 with the plural (دقائق); 11 and above, and here 5-minute steps, with the singular.
    return re.sub(r"\b([3-9]|10) دقيقة", r"\1 دقائق", text)


def render(slots: dict, lang: str) -> dict:
    t = template(lang)
    p, names = t["parts"], t["day_names"]
    weekdays = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
    expected: list[int] = []
    kind = slots.get("kind") or ("advice" if slots.get("status") == "advice" else "keep_usual")
    lines = slots.get("lines") or []
    if kind != "advice" or not lines:
        text = p["expert_needed"] if kind == "expert_needed" else p["keep_usual"]
        used = "expert_needed" if kind == "expert_needed" else "keep_usual"
    else:
        day = names[weekdays.index(slots["weekday"])]
        out = [p["greet"]]
        runs = {x["run_minutes"] for x in lines}
        currents = {x.get("current_run_minutes") for x in lines}
        if len(runs) == 1:
            run = lines[0]["run_minutes"]
            cur = lines[0].get("current_run_minutes")
            if len(currents) == 1 and isinstance(cur, int) and cur != run:
                out.append(p["run_all_vs"].format(day=day, run=run, current=cur))
                expected += [run, cur]
            else:
                out.append(p["run_all"].format(day=day, run=run))
                expected.append(run)
        else:
            out.append(p["run_intro"].format(day=day))
            for x in lines:
                out.append(p["run_item"].format(n=x["n"], run=x["run_minutes"]))
                expected += [x["n"], x["run_minutes"]]
        flushes = {x["flush_minutes"] for x in lines}
        today = bool(slots.get("flush_is_today"))
        fday = names[weekdays.index(slots["flush_weekday"])] if slots.get("flush_weekday") else ""
        if len(flushes) == 1:
            key = "flush_all_today" if today else "flush_all_later"
            out.append(p[key].format(flush_day=fday, flush=lines[0]["flush_minutes"]))
            expected.append(lines[0]["flush_minutes"])
        else:
            out.append(p["flush_intro_today" if today else "flush_intro_later"].format(flush_day=fday))
            for x in lines:
                out.append(p["flush_item"].format(n=x["n"], flush=x["flush_minutes"]))
                expected += [x["n"], x["flush_minutes"]]
        out.append(p["close"])
        text = " ".join(out)
        used = "advice"
    if lang == "ar":
        text = _arabic_counted_noun(text)
    match = Counter(digits_in(text)) == Counter(expected)
    return {
        "lang": lang,
        "dir": t["dir"],
        "text": text if match else None,
        "template": used,
        "template_version": t["template_version"],
        "machine_translated": bool(t["machine_translated"]),
        "machine_label": (MACHINE_LABEL_EN if t["machine_translated"] else None),
        "numbers_expected": expected,
        "numbers_match": match,
        "not_for_a_real_worker": bool(t["machine_translated"]),
    }
