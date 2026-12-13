# Phone testing on the working Twilio line, and suggested changes

The Saqi phone line is set up and tested: a Twilio number imported into ElevenLabs, assigned to the agent "Saqi phone line (Team Visionary)", with webhook tools to the deployed service. Nothing here needs rebuilding. This file says how to use that line for Milestone 3 tester sessions, how to check it before each session, and which changes we suggest.

## How a call flows today

```
Tester's phone  <->  Twilio number (US)  <->  ElevenLabs agent (phone/spec/)
                                                   |  webhook tools
                                                   v
                                Saqi deployed service: /api/agent/tools/get_morning_line
                                                       /api/agent/tools/get_farm_history
```

- Inbound: the tester dials the number. Outbound: `phone/call.py` or `m3/tools/place_test_call.py` asks ElevenLabs to call the tester (`POST /v1/convai/twilio/outbound-call`).
- Audio is 8 kHz mu-law, calls end at 3 minutes, 2 at a time, 40 a day.
- After the call, ElevenLabs keeps the transcript and audio, and extracts four fields (`ran_yesterday`, `minutes_said`, `problem_reported`, `language`). `phone/ledger.py` lists them without numbers or transcripts.

## Before each tester session (2 minutes)

```
export SAQI_PHONE_ENV=~/.config/saqi/phone.env     # the env file outside the repository
python3 m3/tools/preflight.py
```

It reads, and changes nothing: the keys are present, the Twilio account is active and its balance, the number is in ElevenLabs and assigned to the Saqi agent, the agent exists, and the deployed `get_morning_line` answers for F-00. Last line `PREFLIGHT OK` or `PREFLIGHT FAIL <what>`. Variable names are in `m3/.env.example`.

## Placing a tester call (route C in `TEST-PLAN.md`)

Only with Amir's yes, and only to a tester who agreed to be called.

```
python3 m3/tools/place_test_call.py --to +9715XXXXXXXX --tester T1-02 --consent "spoken, 14 Dec 16:00, Lane 5" --yes
```

It places one call through the existing agent and number, waits for it to end, and writes `var/m3-calls/T1-02.json` (outside git) with the conversation id, length, status, the four fields and whether the tool was called. It never writes the phone number or the transcript. To keep audio for the recording, download it from the ElevenLabs conversation page for that id.

## Call test matrix (run once the opening patch is applied)

| # | Case | How | Pass when |
|---|---|---|---|
| C1 | Inbound, English | Teammate dials the number | Minutes for line 1 and line 2 match `get_morning_line` for F-00; stand-in notice said once |
| C2 | Outbound, English | `place_test_call.py` to a teammate | Opens with the neutral greeting, not "Ask me how long to water today" |
| C3 | Language switch | Caller answers in Urdu | Agent switches language and voice, same minutes |
| C4 | Arabic | Caller speaks Gulf Arabic | Arabic voice, same minutes |
| C5 | Silence | Caller says nothing for 15 seconds | Agent prompts once, then ends politely |
| C6 | Off topic | Caller asks about prices | Agent says it only helps with watering and offers the minutes |
| C7 | Emergency | Caller mentions an injury | Agent says to call 999 and ends the call |
| C8 | Tool down | Point the tool at a wrong path in a test branch | Agent says it cannot get today's minutes and invents none |
| C9 | Hang up early | Caller hangs up after the minutes | Fields still extracted; ledger shows the call |

Teammates may run C1 to C9; these are checks, not tester sessions.

## Suggested changes

In order of value for Milestone 3 and the final.

1. **Fix the outbound opening** (found 10 December). Apply `m3/patches/phone-outbound-opening.patch`, run `python3 phone/sync.py`, then `python3 phone/test_sim.py`. Needed before route C tester calls, or the tester hears "Ask me how long to water today" from a call they did not start.
2. **Say the recording notice in the opening**, because ElevenLabs keeps call audio: "This call is recorded for a student project." The patch includes it.
3. **Prefer outbound for testers.** The number is a US number, so a tester in the UAE pays international rates to call it. Route C costs the tester nothing.
4. **Raise the daily limit only for test days**, if more than 40 calls are expected (it will not be). Leave the 3 minute cap.
5. **Check the Twilio balance before 14 December.** It was USD 19.77 on 10 December. Outbound calls to UAE mobiles cost a few tens of US cents a minute at Twilio's published rates; 20 test calls of 2 minutes fit, but check the balance page, do not assume. Any top up is Amir's or Mustafo's decision.
6. **A UAE number for the final**, only if the team decides it is worth the registration effort. Not needed for Milestone 3.
7. **Keep Twilio call recording off.** ElevenLabs already keeps the audio; a second copy in Twilio is one more place a tester's voice lives.

## Troubleshooting

| Symptom | Likely cause | What to do |
|---|---|---|
| `PREFLIGHT FAIL number not assigned` | The number lost its agent after a re-sync | Run `python3 phone/sync.py` (it assigns `ELEVENLABS_PHONE_NUMBER_ID`) |
| Call rings, then silence | Webhook tool slow or the service cold | Open the deployed site once to wake it; retry after 30 seconds |
| `CALL FAIL ... 401` | Wrong or expired key in the env file | Check the env file; never paste keys into chat or commit them |
| Tester hears a US caller ID and does not answer | Unknown international number | Message the tester just before: "Saqi will call you now from a US number" |
| Twilio says trial account | Trial accounts only call verified numbers | Verify the tester's number in Twilio, or upgrade (Amir's or Mustafo's decision) |
