# Saqi design

A calm, confident product with a handmade clay world as its pictures, told as a story you scroll. This file is how the doctrine (`docs/DESIGN-DOCTRINE.md`) is applied in this repository. Rewritten on 10 December 2026 for the immersive pass; Silah follows the same rules (its `docs/DESIGN.md`).

## Principles

1. **One idea per screen, one main action.** Home: Talk to Saqi (a dock under the thumb on a phone, a pill in the header on a laptop, one big button at the end). Card: read it, or print it. Talk: the call button. Map: tap a square.
2. **Show, don't write.** A number, a moving grid, a voice message that plays: never a paragraph that could be one of those.
3. **Arabic and English are equal.** Every string is written in both (`data-l="en"`, `data-l="ar"`); the header switches language and remembers it (`?lang=`, then the last choice). Right to left is set on `<html>` with `dir="rtl"`; layouts use logical properties. The farm card renders its language on the server.
4. **Honesty in one calm place.** The stand-in band stays on whatever shows invented data. Every other honesty note (machine translation, "not a salt measurement", "Saqi advises. The owner decides.", machine voice, sources) lives in the page's About panel, a bottom sheet on a phone. Estimate labels stay beside their numbers on the card.

## Colour (the kit, exactly)

| Token        | Hex     | Use                                                                    |
| ------------ | ------- | ---------------------------------------------------------------------- |
| Paper        | #F7F3EC | Every background                                                       |
| Paper raised | #FCFAF6 | Surfaces on Paper                                                      |
| Sand pale    | #ECE1CF | One quiet section background (the water)                               |
| Deep Palm    | #193F38 | Text; the stand-in band; the AI section                                |
| Saqi Teal    | #146D69 | The one accent: buttons, links, the symbol, the call to action section |
| Frond Green  | #486E4E | Steady, and palms on the forty-year grid (data only)                   |
| Liwa Sand    | #CA824B | The symbol's dots, the drops; never text                               |
| Sand Ink     | #9C5E2E | Slipping, lost counts, sand that carries words                         |

## Type

| Role    | Face                                 | Size (phone to laptop)         |
| ------- | ------------------------------------ | ------------------------------ |
| Hero    | Baloo Bhaijaan 2, 800                | 40 to 88 px                    |
| Display | Baloo Bhaijaan 2, 800                | 34 to 64 px                    |
| Title   | Baloo Bhaijaan 2, 800                | 26 to 40 px                    |
| Body    | Noto Sans 400 / Noto Sans Arabic 400 | 17 px (Arabic line height 1.8) |
| Caption | Noto Sans 500                        | 13 to 14 px                    |

**Why Baloo Bhaijaan 2.** We set six candidates that cover Latin and Arabic on Google Fonts (Readex Pro, Rubik, Alexandria, Baloo Bhaijaan 2, El Messiri, Cairo, with Lemonada and Marhey as outliers) beside the drawn lockup at phone size and chose by eye. Baloo Bhaijaan 2 is the only one whose Latin has the wordmark's heavy, rounded strokes and curled terminals (its a and t echo the drawn a and i), and whose Arabic is a soft rounded naskh that sits beside the drawn ساقي without fighting it. Rubik was close but reads technical; Readex Pro and Alexandria are geometric and cold beside the brush; Lemonada and Marhey are louder than the mark. Licence: SIL Open Font License 1.1, files in `vendor/baloo-bhaijaan-2-5.3.1/`, served at `/card/assets/display-*.woff2`. The names Saqi and ساقي are still always the drawn lockup, never set in a font.

## Motion

One small token set in `web/s/saqi.css`, used everywhere:

| Token          | Value                            | Use                                                                       |
| -------------- | -------------------------------- | ------------------------------------------------------------------------- |
| `--frame`      | 83.333 ms                        | The brand's beat: twelve frames a second, animated on twos                |
| `--ease-step`  | `steps(5, end)`                  | Key moments arrive in five held poses (headlines, the minutes, the drops) |
| `--ease-out`   | `cubic-bezier(0.22, 1, 0.36, 1)` | Everything else settles                                                   |
| `--dur-press`  | 140 ms                           | Touch feedback (every button scales to 0.97)                              |
| `--dur-ui`     | 280 ms                           | Controls, the page leaving                                                |
| `--dur-step`   | 416 ms                           | Five frames on twos                                                       |
| `--dur-reveal` | 720 ms                           | Content arriving, the page arriving, the About sheet                      |

- **The symbol** arrives on twos as in the brand guide (2.4 s, once). Its ElevenLabs sounds load and play only after a tap on the qaf.
- **Scroll scenes** pin with CSS `position: sticky`, so a phone scrolls natively; GSAP ScrollTrigger turns scroll into progress (the forty-year grid, the phone and its minutes, the farm card sliding in). No scroll hijacking, no smooth-scroll library.
- **Page transitions** are cross-document View Transitions: the header stays, the page fades and rises. Browsers without them simply navigate.
- **Reduced motion**: every scene shows its final state, nothing pins, nothing moves, transitions are off.

## The home page, screen by screen

Every screen is a full-bleed field from the whole palette (art direction of 10 December 2026, doctrine section 7): no cards, no callout borders, no eyebrow labels, no Source line per fact. All sources sit in one drawer at the foot of the story.

| Screen     | Field      | One idea                                                                        | What moves                                                                                                                         |
| ---------- | ---------- | ------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| a. Hero    | Paper      | How long to water today, in your own language                                   | The qaf assembles; a tap plays it with sound                                                                                       |
| Opening    | Deep Palm  | Sheikh Hamdan bin Zayed's words of 23 October 2026, beside the official photograph | The whole photograph fades in (the likeness never moves); the words arrive on twos (SplitText); the key phrase is underlined by hand (Rough Notation) |
| b. Loss    | Paper      | Forty years of the 263 real squares near Mezaira'a                              | Scroll scrubs 1986 to 2025: squares green, then sand; the lost count climbs to 76; C-143 is ringed                                 |
| Verdict    | Sand Ink   | 76 of 263 palm squares are gone; the flag was up before 57 of them               | The number counts up on twos                                                                                                       |
| Water      | Saqi Teal  | Pumped about 20 times faster than rain refills it; water up to 10,000 years old (EAD) | Twenty drops fall, one returns; 10,000 counts up; the clay pipe still                                                        |
| Salt       | Sand       | 15 to 20 years, 50%, 8,000 farms (EAD): three stamps                            | Each number is ringed by hand as it arrives                                                                                        |
| c. Product | Paper      | One voice message, line by line                                                 | The phone rises, the minutes arrive; press play and the recorded morning line (five languages) lights each minute as it is said; the farm card slides in |
| d. AI      | Deep Palm  | Where the AI is: the voice agent listens and speaks; the calculator gives every number | "Where the AI is" is underlined by hand; the five language names cycle                                                     |
| e. Why     | Frond      | ADAFSA's 49% and the Water Security Strategy 2036's 21%, and the last metres to the valve | The drop drains to 51%, the ring opens by 21%; each strategy is stamped by hand                                          |
| f. Call    | Saqi Teal  | Ask Saqi how long to water today                                                | One big qaf button with a breathing ring                                                                                           |
| Sources    | Paper      | Every source, in one drawer                                                     | The drop turns as the drawer opens                                                                                                 |

The map's head is a Deep Palm field and its cell panel a flat Sand field; /talk's call is a Deep Palm field; the farm card on screen has a Deep Palm head, the parts' numbers as large numerals, the water on Sand and part 4 as three drawn signs on Deep Palm, while its A4 print stays one plain sheet.

The grid's data is `web/story/cells.json`, rebuilt from `cluster/` by `scripts/story_data.py` (a test fails if it is stale). The voice clips in `web/story/voice/` are the recorded ElevenLabs morning lines from `data/audio/F-00/`, re-encoded at 48 kbit/s mono for the web; the minute cues come from the pauses in each clip.

## Shape and depth

Corners: 12 px on controls, 16 px on surfaces, 20 px on pictures, 32 px on the phone. One soft shadow and one lifted shadow. No gradients except the dock's fade to Paper, no gloss, no emoji, no icon sets (the few glyphs are drawn inline).

## Pictures

Stills from our clay films, one a screen at most: Imran listening (the AI section and /talk), the water leaving the pipe (the water screen), the salt-crusted palm (the salt screen), Abu Saeed with his card (the farm card preview), the palm grove and its channel (the goals). The sources drawer says they are stills from our film. WebP, two widths, sizes set, lazy below the first screen. The map and the card's chart are their own pictures.

One real photograph: the Abu Dhabi Media Office's own picture of H.H. Sheikh Hamdan bin Zayed Al Nahyan's visit to the 5th Al Dhafra Dates Festival (23 October 2026), the visit where he said the words on the opening screen, used with Amir's permission of 10 December 2026. It is shown whole and unaltered (only resized), with the Media Office's mark and a credit; the caption names the occasion, not who is who in the frame; it is never cut out, restyled, drawn, generated or animated (only the whole frame fades in). Source and file hash: `LIBRARIES.md`.

## Weight

Under 600 KB a page on first load, map tiles aside. The home page loads GSAP, ScrollTrigger and SplitText and Rough Notation (about 54 KB compressed together); the voice clips (about 130 KB each) load only when a visitor presses play; the /talk voice library only when the visitor reaches for the call button.

## Checks

`tests/web/test_design.py` opens every page at 390 x 844 and 1440 x 900, saves screenshots to `var/screens/design/`, checks no sideways scroll, tap targets of 44 px, picture sizes, page weight and the honesty lines, and on macOS compares with the references in `tests/web/screens/` (`SAQI_UPDATE_SCREENS=1` after a deliberate change). `tests/web/test_home.py` and `tests/web/test_shared.py` hold the story's words, sources, data and the shared layer.
