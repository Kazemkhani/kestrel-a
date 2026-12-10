# Saqi design

A calm, grown-up product with a handmade clay world as its pictures. Written first, before the design pass of 10 December 2026; Silah follows the same rules (its `docs/DESIGN.md`).

## Principles

1. **One main action per screen.** Home: Talk to Saqi. Card: read it, or print it. Talk: the call button. Map: tap a cell.
2. **Arabic and English are equal.** Same size, same weight class, same place on the page; Arabic gets one step more size and line height (18 px, 1.8). Right to left is set on the element (`lang="ar" dir="rtl"`), never faked with alignment.
3. **Big, quiet, readable.** Body 17 px, line height 1.6, measure under 68 characters. Tap targets 48 px (44 px at the very least).
4. **Never alarm, never guess.** Every honesty line stays where it was: the stand-in band, "not a salt measurement", machine-translated notes, estimate lines, the student-prototype footer.

## Colour (the kit, exactly)

| Token        | Hex              | Use                                                    |
| ------------ | ---------------- | ------------------------------------------------------ |
| Paper        | #F7F3EC          | Every background                                       |
| Paper raised | #FCFAF6          | Surfaces that sit on Paper (Paper with a little white) |
| Deep Palm    | #193F38          | Text; the stand-in band                                |
| Saqi Teal    | #146D69          | The one accent: links, the main button, the symbol     |
| Frond Green  | #486E4E          | Steady (data only)                                     |
| Liwa Sand    | #CA824B          | The symbol's dots and shapes; never text               |
| Sand Ink     | #9C5E2E          | Slipping (data only), and sand that carries words      |
| Soft text    | Deep Palm at 74% | Captions and notes (6:1 on Paper)                      |
| Hairline     | Deep Palm at 12% | Dividers and frames                                    |

One accent per screen: Saqi Teal. The state colours on the map and the card are data, not accents, and always come with their word.

## Type

Noto Sans and Noto Sans Arabic, served from this site. Display 40 px (32 px on a phone), heading 22 to 24 px, body 17 px, caption 14 px; Arabic one step larger. The names Saqi and ساقي are always the drawn lockup from the brand kit (`web/brand/`), never typed in a font.

## Shape and depth

Corners: 12 px on controls, 16 px on surfaces, 20 px on pictures. One soft shadow, used only on raised surfaces: `0 12px 32px -16px rgba(25, 63, 56, 0.28)`. No gradients, no gloss, no dashed boxes, no pill badges, no numbered circles, no emoji, no icon sets.

## Pictures

The stills from our claymation films are the illustration language: Imran at the valve (home), Imran on the phone listening (/talk). At most one picture a screen, cropped to its subject, with a short caption saying it is a still from our clay film. WebP, two widths in `srcset`, `width` and `height` set, lazy-loaded when below the first screen. The card and the map carry no picture: the chart and the map are the pictures there.

## Motion

On twos, at 12 frames a second, as in the brand guide: each pose held, then stepped. Only for the symbol's arrival on the home page (2.4 s, once, never looping) and the live call on /talk. The arrival is silent; its ElevenLabs sounds load and play only after a tap on "Play with sound". With `prefers-reduced-motion`, everything appears complete and still.

## Weight

Under 600 KB a page on first load, map tiles aside, for a cheap Android phone on 4G. The voice library on /talk (about 1 MB) loads only when the visitor reaches for the call button.

## Checks

`tests/web/test_design.py` opens every page at 390 x 844 and 1440 x 900, saves the screenshots to `var/screens/design/`, checks no sideways scroll, tap targets, picture sizes and page weight, and on macOS compares each screenshot with the reference in `tests/web/screens/`.
