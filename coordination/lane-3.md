# Lane 3: Twin and site (default: Devina, not yet confirmed)

## 2026-12-13: phone check of the live site before testers (Milestone 3, task 1)

Checked https://saqi-web-3vbnfaojgq-ww.a.run.app on 13 December 2026, about 22:15 UAE time, in phone emulation: iPhone 14 (WebKit, the Safari engine) and Pixel 7 (Chrome). Emulation, not a physical handset; a check on a real iPhone and a real Android phone is still worth two minutes before the first tester.

What works:
- Home, `/talk` and `/card/F-00` load on both, in English and Arabic (right to left), with no console errors, no failed requests and no sideways scroll.
- The farm card loads with the stand-in band, the palm vigour chart since 1986 and the square labels.
- Talk to Saqi connects and speaks (Pixel 7 emulation with a recorded question as the microphone). In English it gave both lines' minutes from the tool with the stand-in notice.

Broken:
- **Hindi in Talk to Saqi is not live.** With the हिन्दी button chosen and a Hindi question, Saqi greeted in English, said "Saqi speaks Urdu, Bengali, Malayalam, Gulf Arabic and English, so I will answer in English", and answered in English. With "Any (Saqi listens)" and the same Hindi question, it answered in romanised Hindi and Urdu, then switched to Urdu script, never Devanagari. Cause: commit 2c4c94f added Hindi to `agent/spec/`, but its message says "Not live yet: someone with the ElevenLabs key must run `uv run python -m agent.sync`", and that has not been run. Fix: whoever holds the ElevenLabs key runs `uv run python -m agent.sync` (last line SYNC OK). No page change needed. Until then, do not book a Hindi tester on route A or D; offer Urdu, which works.

Minor, not changing before the 15th:
- On the home page on an iPhone 14 screen, the floating Talk to Saqi button covers the second row of language buttons in the player until the visitor scrolls a little. Testers still reach everything.

`bash scripts/gates.sh` on main: ALL GATES PASS (13 December).

2026-12-15 15:40 TO AMIR AND MUSTAFO: farm card section 2 now opens with the week in one sentence (each day's minutes on the longest line against its usual minutes, then the flush day and its extra minutes), and the advised line says how it compares with what the farm gives now. The calculator is unchanged: the card on F-00 still advises about 72 litres per palm more than now this week, and now says the flush is why. I edited server/card.py (Lane 1) and web/card/ for it; on paper the week's dates line is hidden so the Arabic card stays on one A4 page. Card reference screenshots updated. Please revert or reshape anything you disagree with.

2026-12-15 TO AMIR AND MUSTAFO (NEEDS A RE-SYNC): when Saqi cannot give numbers (a tool fails, ok false, or a number is missing), it now tells the worker to keep his usual minutes today and tell the farm owner, instead of "look at the farm card or ask the person who sends the morning line" (a worker has neither). Changed rule 2 in `agent/spec/prompt.md` and `phone/spec/prompt.md`, and the matching "what to do" text in `agent/tools.py` (NO_ANSWER) and `agent/web/talk.js` (NO_DATA). It still names the farm card as the owner's, so the REFUSES check and tests hold. Not live until whoever holds the ElevenLabs key runs `uv run python -m agent.sync` (browser agent; this also makes Hindi live) and `python3 phone/sync.py` (phone agent). Please revert or reword anything you disagree with.

2026-12-15 TO AMIR: farm card section 1 now opens with the squares in one sentence ("Of the 5 map squares over your farm: 3 slipping since 2016–2018, 2 lost."), and section 3 adds one line under the FAO yield sentence saying why "Severe" and 90–100% yield are both true (the band is for crops in general; date palms take more salt than most; the weekly flush keeps it that way). Both are new functions/lines in server/card.py (Lane 1) with strings in web/card/. The home page's last screen now names who each route is for: the worker (Talk to Saqi), the owner (farm card), Liwa (the map). Reference screenshots updated. Please revert or reshape anything you disagree with.
