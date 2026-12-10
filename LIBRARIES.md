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

## Fonts (in `vendor/`, each with its licence file)

| Font | Version | Licence | Source |
| --- | --- | --- | --- |
| Noto Sans, Latin 400, 500, 700 | 5.1.1 | SIL Open Font License 1.1 | npm `@fontsource/noto-sans` |
| Noto Sans Arabic, 400, 600, 700 | 5.1.1 | SIL Open Font License 1.1 | npm `@fontsource/noto-sans-arabic` |

## Services and data (not libraries, listed so nothing is hidden)

| Service | Used for | Terms |
| --- | --- | --- |
| Open-Meteo forecast API | Daily reference evapotranspiration, hourly humidity and wind | API data under CC BY 4.0; credit "Weather data by Open-Meteo.com" (https://open-meteo.com/en/licence, read 10 Dec 2026) |
| FAO Irrigation and Drainage Papers 56 and 29 | The crop factor, the salt tolerance table and the leaching equations (`engine/constants.json`) | Read at fao.org; cited, not copied |
| Landsat Collection 2 Level-2 (USGS) via the Microsoft Planetary Computer | Palm vigour since the 1980s | USGS data in the public domain; credit requested (see `docs/SOURCES.md`) |
| ESA WorldCover 2021 | A check on the map cells only | CC BY 4.0 |
| ElevenLabs text to speech, model `eleven_v4`, library voices | The spoken morning line | Team subscription; library voices belong to their owners; every clip is labelled as a machine voice |
