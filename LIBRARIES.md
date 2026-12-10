# Libraries, fonts and services Saqi uses

The organisers asked every team to list the libraries it used (their answer of 10 December 2026). Every library here is used unmodified, under its own licence, at the version pinned in `uv.lock` (Python) or in the folder name (fonts). All of Saqi's own code was written during the hackathon.

## Python packages (direct dependencies, from `pyproject.toml`, versions as locked in `uv.lock`)

| Package | Version | Licence | What Saqi uses it for |
| --- | --- | --- | --- |
| fastapi | 0.166.0 | MIT | The small web server: `/api/morning-line`, `/card/<farm>`, the site |
| starlette (with fastapi) | 1.10.0 | BSD-3-Clause | Static files, cookies, redirects under FastAPI |
| uvicorn | 0.56.0 | BSD-3-Clause | Runs the server |
| pydantic | 2.14.4 | MIT | Request checking inside FastAPI |
| httpx | 0.29.0 | BSD-3-Clause | Calls to Open-Meteo, the Landsat catalogue and ElevenLabs |
| numpy | 2.5.5 | BSD-3-Clause (with 0BSD, MIT, Zlib, CC0-1.0 parts) | Landsat pixel arithmetic |
| rasterio | 1.5.2 | BSD-3-Clause | Reading Landsat image windows |
| pillow | 13.0.0 | MIT-CMU | Writing the map's image layers |
| earthengine-api | 1.7.56 | Apache-2.0 | Listed for the Earth Engine route; not used by the current pipeline |
| google-genai | 3.8.0 | Apache-2.0 | Listed for Vertex AI; not used by the morning line |
| google-cloud-storage | 3.18.0 | Apache-2.0 | Listed for the deploy; not used by the morning line |
| google-cloud-texttospeech | 2.38.0 | Apache-2.0 | Listed as a text-to-speech fallback; not used (ElevenLabs is) |

Test tools (dev group): pytest 9.2.0 (MIT), playwright 1.65.3 (Apache-2.0, with Chromium for the browser gates).

Also used, not declared directly: websockets 17.4 (BSD-3-Clause, installed with google-genai), by `agent/converse.py` only, for the recorded test conversations with the voice agent.

## JavaScript (vendored unmodified in `agent/web/vendor/`, each with its licence; no CDN, no build step)

| File | Package and version | Licence | What Saqi uses it for |
| --- | --- | --- | --- |
| `elevenlabs-client-1.38.0/lib.iife.js` | npm `@elevenlabs/client` 1.38.0 (published 23 Nov 2026), its own `dist/lib.iife.js` | MIT | The voice conversation on `/talk`: WebRTC session, microphone, client tools |
| inside that file | `livekit-client` 2.26.3, `@livekit/protocol` 1.56.0, `@livekit/mutex` 1.1.1, `@bufbuild/protobuf` 1.10.1, `@elevenlabs/types` 0.31.0, `webrtc-adapter` 9.0.6, `sdp` 3.2.3, `sdp-transform` 2.15.0, `jose` 6.3.1, `loglevel` 1.9.2, `events` 3.3.0, `machina` 7.0.1, `typed-emitter` 2.1.0, `tslib` 2.8.1 | Apache-2.0 (livekit; protobuf Apache-2.0 and BSD-3-Clause), BSD-3-Clause (webrtc-adapter), MIT, 0BSD (tslib); texts in `bundled-licences/` | Dependencies of `@elevenlabs/client` |
| `libsamplerate-js-2.1.2/libsamplerate.worklet.js` | npm `@alexanderolsen/libsamplerate-js` 2.1.2 | MIT, with libsamplerate under BSD-2-Clause | Resampling the microphone in browsers that cannot open it at the wanted rate; self-hosted so the page never loads it from a CDN |

The Saqi lockup and symbol on `/talk` (`agent/web/brand/`) are the team's own, copied unmodified from the Saqi brand kit.

## Fonts (in `vendor/`, each with its licence file)

| Font | Version | Licence | Source |
| --- | --- | --- | --- |
| Noto Sans, Latin 400, 500, 700 | 5.1.1 | SIL Open Font License 1.1 | npm `@fontsource/noto-sans` |
| Noto Sans Arabic, 400, 600, 700 | 5.1.1 | SIL Open Font License 1.1 | npm `@fontsource/noto-sans-arabic` |
| Baloo Bhaijaan 2, Latin and Arabic 700 and 800 | 5.3.1 | SIL Open Font License 1.1 | npm `@fontsource/baloo-bhaijaan-2`; the display face for headlines on every page (`docs/DESIGN.md`) |

## Motion (in `vendor/`, unmodified, with its licence)

| File | Package and version | Licence | What Saqi uses it for |
| --- | --- | --- | --- |
| `gsap-3.15.1/gsap.min.js`, `gsap-3.15.1/ScrollTrigger.min.js` | npm `gsap` 3.15.1 (published 4 Nov 2026) | GSAP Standard "No Charge" License (free for commercial and non-commercial use; not an OSI open-source licence; text in `vendor/gsap-3.15.1/LICENSE.md`) | The home page's scroll story: scroll progress for the forty-year grid, the phone's minutes and the farm card; about 46 KB compressed, home page only. Pinning is CSS `position: sticky`; no smooth-scroll library (Lenis was left out so a phone keeps its own scrolling) |

| `gsap-3.15.1/SplitText.min.js` | npm `gsap` 3.15.1, the same package (SplitText has been free with GSAP since 3.13) | GSAP Standard "No Charge" License, as above | The opening quote: cuts it into words so they arrive in rhythm; about 4 KB compressed, home page only |
| `rough-notation-0.5.1/rough-notation.iife.js` | npm `rough-notation` 0.5.1 (published 30 Oct 2020, the latest release) by Preet Shihn | MIT (`vendor/rough-notation-0.5.1/LICENSE`) | Marks drawn by hand: the key phrase of the quote underlined, the salt numbers ringed, the strategies stamped, "Where the AI is" underlined; about 4 KB compressed, home page only |

No Lottie file is used: the brand's drawn animation (the qaf assembling) is already inline SVG, and no other drawn animation earned its weight.

The shared design layer (`web/s/saqi.css`, `web/s/saqi.js`, `web/s/home.js`) is Saqi's own code, written during the hackathon, with no library.

## Pictures and sounds (the team's own)

| Files | What they are |
| --- | --- |
| `web/art/palm-salt-560.webp`, `-1080.webp`; `web/art/owner-card-560.webp`, `-1080.webp` | The salt-crusted palm and Abu Saeed with his card, stills from the same film, cropped square for the home page |
| `web/story/voice/morning-<lang>.mp3` | The recorded ElevenLabs morning lines of the stand-in farm (`data/audio/F-00/2026-12-10-<lang>.mp3`), re-encoded at 48 kbit/s mono with ffmpeg for the home page; played only after a tap |
| `web/art/imran-valve-640.webp`, `-1200.webp` | Imran at the valve, a still from Team Visionary's own claymation film for Saqi (December 2026), cropped for the home page |
| `agent/web/art/imran-listening-480.webp`, `-960.webp` | Imran listening on the phone, a still from the same film, for `/talk` |
| `web/brand/sound/saqi-arrival.mp3`, `saqi-drop.mp3`, `saqi-drop-2.mp3`, `saqi-settle.mp3` | The symbol's three sounds from the Saqi brand guide, made with ElevenLabs (team subscription) to the brand brief; played on the home page only after a tap on "Play with sound" |

| `web/art/water-pipe-800.webp`, `-1440.webp` | Water leaving a clay pipe into a stone channel, a frame of take S3-t2 of the same film, for the water screen |
| `web/art/palm-grove-800.webp`, `-1440.webp` | The palm grove with its channel, still S8-2 of the same film, for the goals |

Each picture is our own still, and the home page's sources drawer says so.

## The one photograph that is not ours

| File | What it is | Source | Terms |
| --- | --- | --- | --- |
| `web/art/hamdan-bin-zayed-dates-festival-2026-10-23-800.webp`, `-1440.webp` | The official photograph of H.H. Sheikh Hamdan bin Zayed Al Nahyan's visit to the 5th Al Dhafra Dates Festival, Madinat Zayed, 23 October 2026 (frame 2 of the release, the dates hall), resized only from the 1800 x 1200 original (SHA-256 50a0e50d59c8fb59609ba293b37bb0897ea31c82fe553c8989797658c0bea913), WebP quality 74 | Abu Dhabi Media Office, "Hamdan bin Zayed visits 5th Al Dhafra Dates Festival in Madinat Zayed", https://www.mediaoffice.abudhabi/en/arts-culture/hamdan-bin-zayed-visits-5th-al-dhafra-dates-festival-in-madinat-zayed/ ; image https://www.mediaoffice.abudhabi/assets/resized/sm/upload/0s/sq/dp/zm/Branded%20Images%20copy9-0-2064-0-0.webp?k=e0ac93376e (downloaded 10 December 2026) | Used with the team leader's written permission of 10 December 2026; the Media Office's terms ask for written consent to republish, which the team has not yet requested (see the story brief). Credit on the page: "Photo: Abu Dhabi Media Office". Whole frame, unaltered, never animated. Also recorded in the story folder's images/SOURCES.md |

## Services and data (not libraries, listed so nothing is hidden)

| Service | Used for | Terms |
| --- | --- | --- |
| Open-Meteo forecast API | Daily reference evapotranspiration, hourly humidity and wind | API data under CC BY 4.0; credit "Weather data by Open-Meteo.com" (https://open-meteo.com/en/licence, read 10 Dec 2026) |
| FAO Irrigation and Drainage Papers 56 and 29 | The crop factor, the salt tolerance table and the leaching equations (`engine/constants.json`) | Read at fao.org; cited, not copied |
| Landsat Collection 2 Level-2 (USGS) via the Microsoft Planetary Computer | Palm vigour since the 1980s | USGS data in the public domain; credit requested (see `docs/SOURCES.md`) |
| ESA WorldCover 2021 | A check on the map cells only | CC BY 4.0 |
| ElevenLabs text to speech, model `eleven_v4`, library voices | The spoken morning line | Team subscription; library voices belong to their owners; every clip is labelled as a machine voice |
| ElevenLabs Agents Platform (agent "Talk to Saqi") | The voice conversation on `/talk`: listening (`scribe_v3_live`), the language model run by ElevenLabs (`claude-haiku-5-5`, backups `claude-sonnet-5-5`, `gpt-6-luna`) and speech (`eleven_v4_turbo`) | Team subscription; public agent limited by an origin allowlist, 3-minute calls, 2 at once and 150 a day, so no key is on the server; receives the visitor's voice and the farm code, never a farm's access key or location |
