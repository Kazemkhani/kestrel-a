# agent/: Talk to Saqi

Lane 1. A voice agent on ElevenLabs that a farm worker or owner talks to in Urdu, Bengali, Malayalam, Gulf Arabic or English. It answers "how long do I water today?", "when is the next flush?" and "how have the palms on my farm done?" with numbers from Saqi's own calculator and map, read through two tools, never from the voice model.

Agent: `agent_4301m9f1crxqf0xsn6ww398bwwnj` ("Talk to Saqi", private). Ids are in `spec/agent-id.json`; they are not secrets.

## Files

| File                             | What it is                                                                                                             |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| `spec/agent.json`                | The agent as code: LLM, voices, languages, tools, limits. No secret. Keys starting with `_` are notes and are not sent |
| `spec/prompt.md`                 | The system prompt in Saqi's voice, with the hard rules                                                                 |
| `spec/tools/<name>.client.json`  | The two tools as client tools: the `/talk` page answers them (in use today)                                            |
| `spec/tools/<name>.webhook.json` | The same tools as server (webhook) tools, for when the service is deployed                                             |
| `sync.py`                        | Creates or updates the tools and the agent from `spec/`, idempotently                                                  |
| `server.py`                      | `/talk`, its files, `/api/agent/config`, `/api/agent/token` and the two tool routes, included by `server/app.py`       |
| `tools.py`                       | What each tool hands the agent: exact numbers, or a refusal                                                            |
| `stub_morning_line.py`           | CONTRACT STUB for `GET /api/morning-line`, invented numbers, used only while that route is not on the app              |
| `elevenlabs_api.py`              | The small API client; the key comes only from `ELEVENLABS_API_KEY`                                                     |
| `converse.py`                    | Recorded test conversations through the live agent, written to `docs/agent/`                                           |
| `web/`                           | The page: `talk.html`, `talk.css`, `talk.js`, the brand SVGs, and vendored libraries with their licences               |

## Run it

```bash
export ELEVENLABS_API_KEY=$(security find-generic-password -s elevenlabs-api -w)   # this shell only
uv run python -m agent.sync            # create or update the agent; last line SYNC OK agent=... tools=client
uv run uvicorn server.app:app --port 8080   # then open http://localhost:8080/talk
uv run python -m agent.converse        # recorded test conversations; last line CONVERSE OK 6 conversations
uv run pytest -q tests/agent           # no network, no key needed
```

Without `ELEVENLABS_API_KEY` the page still loads and says the voice is not set up; the token route answers 503.

## How a call works

1. The page asks our server for a conversation token (`GET /api/agent/token`). The server asks ElevenLabs with the key (`GET /v1/convai/conversation/token?agent_id=`) and returns only the token, which is short-lived. The key never reaches the browser. The route allows 12 tokens per device per 10 minutes, and the agent itself caps calls at 5 minutes and 300 a day.
2. The page starts a WebRTC session with `@elevenlabs/client` (vendored, no CDN), with the chosen language as an override (or none, and the agent's language detection follows the speaker), and the farm code as the dynamic variable `farm_id`.
3. When the agent calls `get_morning_line` or `get_farm_history`, the page calls our own route (`/api/agent/tools/<name>`) and returns its JSON to the agent unchanged.

## Farm access

- Stand-in farms (`data/farms/<code>.json` with `"fixture": true`, today only F-00) are open to anyone.
- A real farm is answered only when the page was opened from that farm's private link, `/talk#farm=F-03&token=...` (the fragment never reaches a server log; `?farm=&token=` also works). The page removes the token from the address bar, keeps it in memory, and sends it only as the `X-Saqi-Farm-Token` header on the two tool routes. It never goes to ElevenLabs, into the prompt or into a dynamic variable. Our route passes it to the calculator, which checks it.
- An unknown farm, a real farm without its token and a refused token all get the same 404 answer, "this farm's data is not available here", with the instruction to point to the farm card. The agent then says it cannot give the numbers and names the farm card (tested live in `docs/agent/transcript-en.md`, last turn).
- No tool answer carries coordinates, outlines or a bounding box (tested).
- `get_farm_history` serves stand-in farms only for now: real farms' plot links live in `private/` and no token check exists for them yet.

## Contract assumed for `/api/morning-line`

The calculator's route is being built on `wp/morning-line`. Until it is registered on the app, the tool reads `stub_morning_line.py`; once `server/app.py` has a route at `/api/morning-line` (before the site mount), `agent/server.py` calls it in process instead, with no flag to flip, and `/api/agent/config` says `"morning_line_source": "calculator"`. `tools.morning_line_view` reads these fields, and refuses rather than guesses when one is missing:

- `status`: `advice` or `keep_usual`; `farm`, `date`, `day_name`, `fixture` (stand-in or not), `stub`
- `lines[]`: `line_id`, `run_minutes`, `current_run_minutes` (number objects or plain numbers)
- `flush`: `day_name`, `date`, `minutes_per_line`, or null
- `working[]`: `what`, `value`, `unit`, `kind`, `source`, `assumption`
- `spoken_text`, `spoken_lang`; `safety.reason`
- the token: passed as the query parameter `token` and the header `X-Saqi-Farm-Token` (`CALCULATOR_TOKEN_PARAM` in `server.py`); 401, 403 and 404 all mean not available.

If the real route names a field differently, change `tools.morning_line_view` and `CALCULATOR_TOKEN_PARAM` only, and run `uv run pytest -q tests/agent` and `uv run python -m agent.converse`.

## Server tools, for when the service is deployed

Client tools need the browser. For a phone number, or to stop trusting the browser with tool results, switch to the webhook versions, which ElevenLabs calls on our deployed routes:

```bash
uv run python -m agent.sync --tools webhook --base-url https://<deployed service>
```

The webhook tools call `GET <base>/api/agent/tools/get_morning_line?farm=&lang=` and `.../get_farm_history?farm=`. On a phone call there is no private link, so only stand-in farms answer until a caller can be tied to a farm in a way the owner agreed to. Switching back is `uv run python -m agent.sync` (client tools).

## Putting it on a phone number (not done; needs Amir)

1. Deploy the service (WP-04, needs Amir's "deploy: yes"), so the webhook tools have a public HTTPS address.
2. `uv run python -m agent.sync --tools webhook --base-url https://<service>`.
3. A number: buy or reuse a Twilio number and import it into ElevenLabs (Agents, Phone numbers, Twilio native integration, with the Twilio account SID and auth token), or connect a SIP trunk; then assign the number to "Talk to Saqi". A UAE number needs Twilio's regulatory bundle; an international number is quicker for a demo.
4. On the phone there are no language chips: the agent starts in English and switches with language detection (tested in `docs/agent/transcript-detect-bn.md`). Set the agent's `tts.agent_output_audio_format` and `asr.user_input_audio_format` to `ulaw_8000` only if the telephony provider asks; the Twilio native integration sets them itself.

## Voices

| Language                              | Voice                                                 | Id                     |
| ------------------------------------- | ----------------------------------------------------- | ---------------------- |
| English (first language of the agent) | George, warm British storyteller (ElevenLabs premade) | `JBFqnCBsd6RMkjVDRZzb` |
| Urdu                                  | Reva, warm Urdu narration (VOICES.md winner)          | `UT6USLtoAlXHj5k4sOLY` |
| Bengali                               | Aslam Hasib (VOICES.md winner)                        | `eM84FpDatw6DWP4RF1iB` |
| Malayalam                             | Manikandan (VOICES.md winner)                         | `ZDJM0nlhLoAeknyir3H0` |
| Gulf Arabic                           | Maryam Essa, Kuwaiti (VOICES.md runner-up)            | `w0uhBAmNIG5kUDeaFEsA` |

The Arabic winner, Mohammed (Emirati), has live moderation turned on by its owner, and ElevenLabs refuses such voices for agents. Yousuf (Emirati, `WcswLmU3iGeMrhxfWXKN`, no moderation) is the male alternative to listen to.

Model choices (10 Dec 2026): LLM `claude-haiku-5-5` with low reasoning effort (with none, its planning once leaked into speech), backups `claude-sonnet-5-5` then `gpt-6-luna`; no Gemini. Speech `eleven_v4_turbo`, the v4 model the ElevenLabs docs give for real-time agents. Listening `scribe_v3_live` (the platform default for this agent).

## Open

- Every non-English greeting and test question is machine translated by Claude and unchecked. A native speaker checks them before any worker hears them.
- Nobody has listened to the agent in Urdu, Bengali, Malayalam or Arabic yet; the recorded tests are text only.
- Rotate the ElevenLabs key after the hackathon (`ELEVENLABS.md`).
