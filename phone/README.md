# Saqi by phone (ElevenLabs and Twilio)

A farm worker calls Saqi's number, or Saqi calls him, and hears how long to water each line today. Any phone works: no app, no data plan. Saqi speaks Urdu, Bengali, Malayalam, Gulf Arabic or English. Hindi is in the spec (`spec/agent.json`, `spec/prompt.md`) and reaches the live agent when `sync.py` next runs.

- **Numbers it says** come from Saqi's deployed calculator (`/api/agent/tools/get_morning_line` and `get_farm_history`) through two webhook tools. The voice model never makes a number up.
- **Stand-in farm only.** A caller cannot prove which farm he is on, so the line serves F-00, which is invented. Every call says so once.
- **Separate from Talk to Saqi** (`agent/`, in the browser). This agent copies its rules, voices and tools and adapts them for 8 kHz phone audio. Nothing outside `phone/` changes.

## Files

| File | What it does |
|---|---|
| `spec/agent.json` | The agent as code: model, voices, languages, phone audio (8 kHz μ-law), call limits, and the four fields read after each call. No secrets. |
| `spec/prompt.md` | The phone prompt: Saqi's rules, then two short questions at the end of the call |
| `spec/tools/*.webhook.json` | `get_morning_line` and `get_farm_history`, the same tools as `agent/spec/` |
| `sync.py` | Creates or updates the tools and the agent, and gives it the Twilio number. Safe to run again. |
| `call.py` | Places one outbound morning call, only to someone who agreed to be called |
| `ledger.py` | What each call recorded. No phone number or transcript is written out. |
| `test_sim.py` | Two simulated callers (English and Urdu) against the live agent and real tools. No phone needed. |
| `test-results/` | The transcripts from the last simulated run |
| `el.py` | A small ElevenLabs client. Reads keys, never prints them. |

`sync.py` writes the agent, tool and number ids to `agent-id.json`, which stays out of git.

## Run it

Python 3 and its standard library only. Keys come from the environment or from `~/.config/saqi/phone.env` (or the file named by `SAQI_PHONE_ENV`), never from this repository:

- `ELEVENLABS_API_KEY`
- `ELEVENLABS_PHONE_NUMBER_ID`: the Twilio number, imported into ElevenLabs

```
cd phone
python3 sync.py                                    # after editing the prompt or spec
python3 test_sim.py                                # last line SIM OK 2/2
python3 call.py --to +971000000000 --farm F-00 --yes   # one call, only with the person's agreement
python3 ledger.py                                  # what the calls recorded
```

## A call

1. Saqi greets the caller in English and names the languages. When the caller speaks Urdu, Bengali, Malayalam or Arabic, it switches language and voice.
2. "How long do I water today?" calls `get_morning_line(F-00, lang)`: minutes per line and the flush day.
3. It asks two short questions, once each: did you run yesterday's minutes, and is anything broken?
4. It hangs up on goodbye. Calls end at 3 minutes.
5. After the call, ElevenLabs reads four fields: `ran_yesterday`, `minutes_said`, `problem_reported`, `language`. `ledger.py` lists them: the raw data for litres applied against litres needed.

## Tested, 10 December 2026

- **Simulated:** `test_sim.py` gave `SIM OK 2/2`. English: 185 and 180 minutes, the flush minutes, the stand-in notice, then a leak report. Urdu: the same numbers, all in Urdu. Transcripts in `test-results/`.
- **One real call** to a team member's mobile in the UAE, over Twilio: 36 seconds, clear audio, the live tool called, 185 and 180 minutes read correctly with the stand-in notice. The caller hung up before the two questions.
- **Found on that call:** when Saqi places the call, it still says "Ask me how long to water today". On an outbound call it should open with today's minutes, then ask the two questions. Not fixed yet.

## Limits

- At most 3 minutes a call, 2 calls at a time, 40 a day.
- The number is a US Twilio number, so a worker in the UAE pays international rates to call it. Outbound calls (`call.py`) are the realistic route until a UAE number is registered.
- Phone calls send no browser origin, so the call limits are what hold the cost down.
- Every non-English line is machine translated. A native speaker of each language checks it before any worker hears it.
