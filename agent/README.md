# agent/: Talk to Saqi

Lane 1. A voice agent on ElevenLabs that a farm worker or owner talks to in Urdu, Bengali, Malayalam, Gulf Arabic or English. It answers "how long do I water today?", "when is the next flush?" and "how have the palms on my farm done?" with numbers from Saqi's own calculator and map, read through two tools, never from the voice model.

Agent: `agent_4301m9f1crxqf0xsn6ww398bwwnj` ("Talk to Saqi", public, behind ElevenLabs' own safeguards). Ids are in `spec/agent-id.json`; they are not secrets.

## Files

| File                             | What it is                                                                                                             |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| `spec/agent.json`                | The agent as code: LLM, voices, languages, tools, limits. No secret. Keys starting with `_` are notes and are not sent |
| `spec/prompt.md`                 | The system prompt in Saqi's voice, with the hard rules                                                                 |
| `spec/tools/<name>.client.json`  | The two tools as client tools: the `/talk` page answers them (in use today)                                            |
| `spec/tools/<name>.webhook.json` | The same tools as server (webhook) tools, for when the service is deployed                                             |
| `sync.py`                        | Creates or updates the tools and the agent from `spec/`, idempotently                                                  |
| `server.py`                      | `/talk`, its files, `/api/agent/config`, `/api/agent/token` (development only) and the two tool routes, included by `server/app.py`       |
| `tools.py`                       | What each tool hands the agent: exact numbers, or a refusal                                                            |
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

The server needs no key: the page connects to the public agent by its id. For development with a signed conversation URL instead, run the server with `SAQI_AGENT_TOKEN_ROUTE=1` and the key in that shell; without the flag `/api/agent/token` answers 404, and the image never sets it.

## How a call works

1. No ElevenLabs key is on the server (the standing rule: no API key goes onto Google Cloud). The agent is public, protected by ElevenLabs' own safeguards, set in `spec/agent.json` and read back from the API on 10 Dec 2026:
   - origin allowlist: `saqi-web-3vbnfaojgq-ww.a.run.app`, plus `localhost` and `127.0.0.1` for development (ElevenLabs matches the hostname without its port; `localhost:8080` was refused in a probe);
   - `require_origin_header: true`: a connection without an Origin is refused;
   - calls end at 3 minutes (`max_duration_seconds: 180`);
   - at most 2 calls at once (`agent_concurrency_limit: 2`, `bursting_enabled: false`);
   - at most 150 conversations a day (`daily_limit: 150`, the only daily cap the platform offers per agent);
   - `enable_auth: false`, because the docs say not to combine signed URLs with an allowlist.
   Probed live: the production origin connects; `https://evil.example`, a look-alike `...a.run.app.evil.example` and no Origin are refused with "Access denied. Your domain is not authorized to connect to this agent." A program outside a browser can forge an Origin, so the call limits are the backstop on cost.
2. The page starts a WebSocket session with `@elevenlabs/client` (vendored, no CDN) using the agent id only. WebSocket, not WebRTC: a browser WebSocket carries the page's Origin for the allowlist, while a WebRTC join reached the agent without one and was refused (10 Dec 2026). The session starts with the chosen language as an override (or none, and the agent's language detection follows the speaker), and the farm code as the dynamic variable `farm_id`.
3. When the agent calls `get_morning_line` or `get_farm_history`, the page calls our own route (`/api/agent/tools/<name>`) and returns its JSON to the agent unchanged.

## Farm access (server/access.py decides)

- Stand-in farms (`fixtures/farms/`, `"stand_in": true`, today only F-00) are open to anyone.
- A real farm is answered only with that farm's own credential, which our tool route passes on to `GET /api/morning-line` and its access check:
  - its farm key, when the page was opened as `/talk#farm=F-01&key=<farm key>`. The fragment never reaches a server or a log; the page removes it from the address bar, keeps the key in memory and sends it only as the `X-Saqi-Farm-Key` header to our two tool routes. It never goes to ElevenLabs, into the prompt or into a dynamic variable (the agent gets only the farm code); or
  - the owner's session cookie, which the browser sends by itself on a phone where the owner opened the farm card's private link (`/card/F-01?code=...`); then `/talk#farm=F-01` is enough.
- An unknown farm, a real farm without its credential and a refused one all get the same 404, "this farm's data is not available here", with the instruction to point to the farm card. The agent then says it cannot give the numbers and names the farm card (`docs/agent/transcript-en.md`, last turn; `tests/agent/test_tool_routes.py`).
- No tool answer carries coordinates, a grid point, outlines or the weather block (tested): the view copies named fields only.
- `get_farm_history` serves stand-in farms only for now: real farms' plot links live in `private/` and no access check exists for them yet.

## The calculator behind `get_morning_line`

The tool route calls `GET /api/morning-line` (server/morning_api.py) in process, through its own access check, and `tools.morning_line_view` keeps only: `farm_code`, `stand_in`, `date`, `status`, `line_slots.day_name_en`, each line's `line_id`, `n`, `run_minutes`, `current_run_minutes` and `flush_minutes`, the flush day and date, `spoken.text` in the asked language (with its machine-translated flag), and one line per working step with its result and the document it rests on. A missing run minute makes the view refuse; `keep_usual` gives no minutes at all. A contract stub stood in for the route while it was built on `wp/morning-line`; it was removed once the route reached dev.

## Server tools, for when the service is deployed

Client tools need the browser. For a phone number, or to stop trusting the browser with tool results, switch to the webhook versions, which ElevenLabs calls on our deployed routes:

```bash
uv run python -m agent.sync --tools webhook --base-url https://<deployed service>
```

The webhook tools call `GET <base>/api/agent/tools/get_morning_line?farm=&lang=` and `.../get_farm_history?farm=`. On a phone call there is no private link: ElevenLabs calls our routes without a farm key, so only stand-in farms answer until a caller can be tied to a farm in a way the owner agreed to (for example a per-farm key held in an ElevenLabs secret and chosen by a spoken code, which needs Amir's decision). Switching back is `uv run python -m agent.sync` (client tools).

## Putting it on a phone number (not done; needs Amir)

1. Deploy the service (WP-04, needs Amir's "deploy: yes"), so the webhook tools have a public HTTPS address. Phone calls carry no browser Origin: the number is attached to the agent inside ElevenLabs, so check on the first test call that the allowlist does not refuse it, and if it does, give the phone line its own copy of the agent without an allowlist.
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
