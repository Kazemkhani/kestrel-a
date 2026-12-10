"""CONTRACT STUB for GET /api/morning-line. Not the calculator. Every number here is invented.

The real endpoint is being built on branch wp/morning-line (engine/morning.py behind a route in
server/). Until it is on dev, the agent's tool reads this stub, which answers in the shape the
agent expects (agent/README.md, "Contract assumed for /api/morning-line"). The moment the real
route is registered on the app, agent/server.py stops using this file: no switch to flip.

Rules this stub keeps, so nobody mistakes it for a result:
- `stub` is true and `stub_note` says so; `fixture` is true; every number object's `source`
  starts with "CONTRACT STUB".
- It answers for the stand-in farm F-00 only; any other farm is unknown.
- The stand-in inputs it lists are copied from data/morning/F-00/2026-12-11.json (Lane 2's
  stand-in bundle) and keep their own labels.
"""

from __future__ import annotations

STUB_SOURCE = "CONTRACT STUB in agent/stub_morning_line.py: invented, not calculated"
STUB_NOTE = ("CONTRACT STUB standing in for GET /api/morning-line from branch wp/morning-line "
             "until it lands on dev. Invented numbers, not a result.")
LANGS = ("ur", "bn", "ml", "ar", "en")
FARMS = ("F-00",)


def _invented(value: float | int | str | None, unit: str) -> dict:
    return {"value": value, "unit": unit, "kind": "simulated", "source": STUB_SOURCE,
            "assumption": "invented for the contract stub; the calculator replaces it"}


def morning_line(farm: str, lang: str) -> dict | None:
    """The stub answer for one farm and language, or None for an unknown farm."""
    if farm not in FARMS:
        return None
    lines = [
        {"line_id": "L1", "run_minutes": _invented(45, "minutes"),
         "current_run_minutes": {"value": 90, "unit": "minutes", "kind": "measured",
                                 "source": "STAND-IN: invented, not measured"}},
        {"line_id": "L2", "run_minutes": _invented(50, "minutes"),
         "current_run_minutes": {"value": 90, "unit": "minutes", "kind": "measured",
                                 "source": "STAND-IN: invented, not measured"}},
    ]
    working = [
        {"step": 1, "what": "today's evaporative demand (ET0)", "value": 4.2, "unit": "millimetres per day",
         "kind": "simulated", "source": "STAND-IN: invented, not measured",
         "assumption": "STAND-IN: an invented number in place of the Open-Meteo forecast"},
        {"step": 2, "what": "ground each palm draws from", "value": 64, "unit": "square metres per palm",
         "kind": "simulated", "source": "STAND-IN: invented, not measured",
         "assumption": "STAND-IN: invented palm spacing multiplied by invented row spacing"},
        {"step": 3, "what": "the farm's own emitters on line L1", "value": 30.0,
         "unit": "litres per palm per hour", "kind": "simulated", "source": "STAND-IN: invented, not measured",
         "assumption": "STAND-IN: invented emitters per palm times invented emitter flow"},
        {"step": 4, "what": "well reading (conductivity of the well water)", "value": 6.1, "unit": "dS/m",
         "kind": "measured", "source": "STAND-IN: invented, not measured (as if by a calibrated pen)"},
        {"step": 5, "what": "crop factor, efficiency and flush share", "value": None, "unit": "no unit",
         "kind": "simulated", "source": STUB_SOURCE,
         "assumption": "not given by the stub: the calculator reads each at its FAO source"},
        {"step": 6, "what": "run minutes per line, rounded up to the next 5", "value": "L1 45, L2 50",
         "unit": "minutes", "kind": "simulated", "source": STUB_SOURCE,
         "assumption": "invented for the contract stub"},
    ]
    spoken = ("Good morning. Today, Friday, run line L1 for 45 minutes and line L2 for 50 minutes, "
              "not 90. On Monday, add one long flush: 120 minutes on each line, to wash the salt "
              "below the roots. This is advice. The owner decides.")
    return {
        "contract": "morning-line, agent stub 1",
        "stub": True,
        "stub_note": STUB_NOTE,
        "fixture": True,
        "farm": farm,
        "lang": lang,
        "date": "2026-12-11",
        "day_name": "Friday",
        "status": "advice",
        "lines": lines,
        "flush": {"day_name": "Monday", "date": "2026-12-14",
                  "minutes_per_line": _invented(120, "minutes")},
        "working": working,
        "spoken_text": spoken,
        "spoken_lang": "en",
        "machine_translated": False,
        "safety": {"passed": True, "rule": "every constant checked at its source before any advice",
                   "reason": "CONTRACT STUB: no check was run; invented numbers"},
    }
