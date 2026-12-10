"""The spoken line: templates in five languages, numbers checked, right-to-left for Arabic and Urdu."""

import json

import pytest

from voice import lines
from voice.lines import LANGS, digits_in, render

ADVICE = {"status": "advice", "kind": "advice", "weekday": "thursday", "flush_weekday": "friday",
          "flush_is_today": False,
          "lines": [{"n": 1, "line_id": "L1", "run_minutes": 185, "flush_minutes": 290, "current_run_minutes": 180},
                    {"n": 2, "line_id": "L2", "run_minutes": 180, "flush_minutes": 280, "current_run_minutes": 180}]}
SAME = {**ADVICE, "lines": [{"n": 1, "line_id": "L1", "run_minutes": 40, "flush_minutes": 120, "current_run_minutes": 90},
                            {"n": 2, "line_id": "L2", "run_minutes": 40, "flush_minutes": 120, "current_run_minutes": 90}]}


@pytest.mark.parametrize("lang", LANGS)
def test_every_language_renders_with_its_numbers(lang):
    for slots, expected in ((ADVICE, [1, 185, 2, 180, 1, 290, 2, 280]), (SAME, [40, 90, 120])):
        r = render(slots, lang)
        assert r["numbers_match"] is True and r["text"]
        assert sorted(digits_in(r["text"])) == sorted(expected)


def test_direction_and_machine_label():
    for lang in ("ar", "ur"):
        assert render(ADVICE, lang)["dir"] == "rtl"
    for lang in ("en", "hi", "bn", "ml"):
        assert render(ADVICE, lang)["dir"] == "ltr"
    assert render(ADVICE, "en")["machine_translated"] is False
    for lang in ("ar", "ur", "hi", "bn", "ml"):
        r = render(ADVICE, lang)
        assert r["machine_translated"] is True and r["not_for_a_real_worker"] is True
        assert r["machine_label"] == "Machine translated, not yet checked by a native speaker"


def test_english_words():
    assert render(SAME, "en")["text"] == (
        "Good morning. Today, Thursday, run each line for 40 minutes, not 90. On Friday, add one long flush: "
        "120 more minutes on each line, to wash the salt below the roots. This is advice. The owner decides.")
    flush_today = render({**SAME, "weekday": "friday", "flush_is_today": True}, "en")["text"]
    assert "Today, add one long flush as well: 120 more minutes" in flush_today


def test_keep_usual_and_expert_ignore_any_numbers():
    for kind, start in (("keep_usual", "Good morning. Today, keep your usual schedule. Saqi has no new advice"),
                        ("expert_needed", "Good morning. Today, keep your usual schedule. The well reading needs")):
        r = render({**ADVICE, "status": "keep_usual", "kind": kind}, "en")
        assert r["text"].startswith(start) and digits_in(r["text"]) == []
        for lang in LANGS:
            assert render({**ADVICE, "status": "keep_usual", "kind": kind}, lang)["numbers_match"]


def test_arabic_counts_small_numbers_with_the_plural():
    one = {**SAME, "lines": [{"n": 1, "line_id": "L1", "run_minutes": 10, "flush_minutes": 25, "current_run_minutes": None}]}
    t = render(one, "ar")["text"]
    assert "10 دقائق" in t and "25 دقيقة" in t


def test_local_digits_are_read_as_numbers():
    assert digits_in("٤٥ دقيقة و ۱۸۰ و ৪০ و ൪൫") == [45, 180, 40, 45]


def test_a_template_that_changes_a_number_is_discarded(monkeypatch):
    bad = json.loads(json.dumps(lines.template("en")))
    bad["parts"]["run_all_vs"] = "Today, {day}, run each line for {run}5 minutes, not {current}."
    monkeypatch.setattr(lines, "template", lambda lang: bad)
    r = render(SAME, "en")
    assert r["numbers_match"] is False and r["text"] is None


def test_templates_have_the_same_parts_and_no_dashes():
    parts = set(lines.template("en")["parts"])
    for lang in LANGS:
        t = lines.template(lang)
        assert set(t["parts"]) == parts and len(t["day_names"]) == 7
        for text in t["parts"].values():
            assert "—" not in text and "–" not in text


def test_hindi_words_and_digits():
    r = render(SAME, "hi")
    assert r["numbers_match"] is True and r["template_version"] == "hi-1"
    assert r["text"].startswith("सुप्रभात। आज, गुरुवार, हर लाइन 40 मिनट चलाएँ, 90 नहीं।")
    assert "शुक्रवार को एक लंबा फ्लश भी करें" in r["text"]
    # Devanagari digits are read back like any other script's
    assert digits_in("लाइन १, १८५ मिनट") == [1, 185]
