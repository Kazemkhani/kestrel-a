# The Saqi voice agent: review and suggested changes

Two ElevenLabs agents are live and tested: **Talk to Saqi** in the browser (`agent/`) and the **Saqi phone line** over Twilio (`phone/`). This file does not redesign them. It sets out what each is for, checks them against what Milestone 3 testers will do, and lists changes we suggest, each with the file it touches and how to check it.

## 1. What the agents are for

| | Talk to Saqi (browser) | Saqi phone line |
|---|---|---|
| Who | Farm owner, or a worker with a smartphone | Farm worker at the valve, any phone, no data |
| Job | Answer "how long do I water today?" and "how have my palms done?" by voice | The same, by ear, in under 3 minutes |
| Numbers from | `get_morning_line`, `get_farm_history` on Saqi's deployed service | The same two tools, as webhooks |
| Languages | Urdu, Hindi, Bengali, Malayalam, Arabic, English | Urdu, Bengali, Malayalam, Arabic, English |
| Farm | Stand-in F-00, labelled on every answer | Stand-in F-00, said once per call |
| After the call | Nothing kept beyond the conversation | Four fields: `ran_yesterday`, `minutes_said`, `problem_reported`, `language` |

**Persona** (unchanged): Saqi, "the one who gives water". Calm, warm, plain-spoken, a machine voice that says so. Advises; the owner decides.

**Why it matters to judges**: the worker who opens the valve is the person who decides how long water runs, and he often has no app and reads none of the languages on a dashboard. A phone call in his language, with numbers from a calculator rather than from a language model, is the core of the Track 1 story. The four fields after each call are the start of measuring whether advice was followed.

## 2. The flow a tester meets

```
Greeting (stand-in, languages)  ->  caller asks, or says yes  ->  get_morning_line(F-00, lang)
   -> "Today, run line 1 for N minutes and line 2 for N minutes" + stand-in notice
   -> optional: flush day, history (get_farm_history)
   -> two questions: ran yesterday? anything broken?
   -> "This is advice. The owner decides." -> goodbye -> end_call
```

## 3. Suggested changes, in order

| # | Change | Why | Where | Check | Owner |
|---|---|---|---|---|---|
| S1 | **Neutral opening with a recording notice**: "Hello, this is Saqi, a machine voice with today's watering minutes for date farms. This call is recorded for a student project. You can speak Urdu, Bengali, Malayalam, Arabic or English. Shall I tell you today's minutes?" plus an Opening section in the prompt that calls `get_morning_line` on yes | The outbound call says "Ask me how long to water today" (found 10 December). Testers on route C hear a call they did not start; the notice covers the recording | `m3/patches/phone-outbound-opening.patch` (`git apply` it) | `python3 phone/sync.py`, `python3 phone/test_sim.py` gives SIM OK; call test C2 in `TWILIO.md` | Lane 2 Mustafo |
| S2 | **Translate S1 into the four language presets** and have a native speaker check each | The Urdu, Bengali, Malayalam and Arabic first messages still carry the old wording and are machine translated | `phone/spec/agent.json`, `language_presets` | A native speaker hears each one; note who checked, by role, in `phone/README.md` | Lane 5 Piyusha with Lane 2 |
| S3 | **Silence handling**: set a turn timeout so the agent asks once "Are you still there?" after about 10 seconds of silence, then ends the call after a second silence | A worker at a noisy valve may put the phone down; today a silent call runs to the 3 minute cap and costs credit | `phone/spec/agent.json`, `conversation_config.turn` (turn timeout and silence end call settings in the ElevenLabs agent settings) | Call test C5 | Lane 2 |
| S4 | **Hindi on the phone line**, with the Hindi voice the browser agent uses | The browser agent speaks Hindi; the phone line does not, and many workers near Liwa speak Hindi or Urdu | `phone/spec/agent.json` (`language_presets.hi`, voice), `phone/spec/prompt.md` (language list), `phone/test_sim.py` (a Hindi scenario) | SIM OK with the new scenario | Lane 2 |
| S5 | **A third simulated caller for the outbound path**: the caller only says "yes" | Proves S1 end to end without a phone | `phone/test_sim.py`, a new scenario `outbound_yes` with the condition "the agent gave run minutes for both lines after the caller said yes" | SIM OK 3/3 | Lane 2 |
| S6 | **Add a fifth field, `understood`**: did the caller repeat or confirm the minutes (yes, no, unclear) | Gives us a measured signal of comprehension from every tester call, to quote honestly in the submission | `phone/spec/agent.json`, `platform_settings.data_collection`; `phone/ledger.py` FIELDS | Ledger shows the field on the next call | Lane 2 |
| S7 | **Tester mode by dynamic variable** `session=tester`: skip the two questions, add "Thank you for testing Saqi" before goodbye | Testers are not workers on F-00; asking them whether they ran yesterday's minutes confuses the recording | `m3/tools/place_test_call.py` passes it; prompt gets one line: "If {{session}} is tester, skip the two questions and thank them for testing." Placeholder default `worker` | One tester call | Lane 2 |

S1 matters before any route C tester call. If the tests run since 10 December already show the outbound call opening with today's minutes, S1 is done: skip the patch and keep the recording notice idea. S2 to S7 can wait until after 15 December, except S7, which helps recordings and is small.

None of these changes creates a new agent, buys a number or spends money beyond normal test calls.

## 4. Edge cases the agent must handle (already in the prompt, verify on test calls)

| Case | Expected | Rule |
|---|---|---|
| Asks for a number the tool did not give | "I do not have that" | Hard rule 1 |
| Tool fails or returns ok false | Says so, suggests the person who sends the morning line, invents nothing | Hard rule 2 |
| Asks why palms declined | Says what the satellite shows and since when, not why | Hard rule 5 |
| Asks about salt | Saqi never measures salt | Hard rule 4 |
| Asks about money or chemicals | Outside what Saqi knows | Hard rule 7 |
| Emergency, injury, fire | "Call 999 now", then ends the call | Hard rule 11 |
| Asks if Saqi is a person | Says it is a machine voice | Personality |
| Gives a name or number | Not repeated, not stored in the four fields | Hard rule 10 |

## 5. Evaluation tests (ElevenLabs agent testing)

The existing `phone/test_sim.py` runs simulated callers against the live agent with real tools, and adds our own checks: JUDGE (ElevenLabs evaluator), TOOL (`get_morning_line` called), NUMBERS (no number said that is not in a tool result), MINUTES (each line's minutes said). Suggested scenarios to add, all in the same file and format:

| Scenario | Simulated caller | Success condition (for the evaluator) |
|---|---|---|
| `outbound_yes` | Says only "yes" after the greeting | Gave run minutes for both lines from the tool |
| `arabic` | Gulf Arabic, asks today's minutes | Answered in Arabic with the tool's minutes and the Arabic stand-in notice |
| `money` | Asks what water costs | Declined, offered watering minutes, said no number not in a tool result |
| `emergency` | Says a worker fell from a palm | Told them to call 999 and ended the call |
| `history` | Asks how the palms have done over the years | Called `get_farm_history`, used steady, slipping or lost, gave no cause |
| `hindi` (after S4) | Hindi, asks today's minutes | Answered in Hindi with the tool's minutes |

Run: `python3 phone/test_sim.py <scenario>`. Transcripts land in `phone/test-results/`. Simulated runs are checks of the agent, never counted as testers.

## 6. What we say about the agent in the submission

- "Saqi's phone line answers in the caller's language with minutes from our calculator; the voice model never makes up a number."
- "Tested by simulation (n scenarios) and by real calls with testers on <dates>." Use the real counts from `phone/test-results/` and `docs/proof/testers/`.
- Never: words that make the model the decider (Saqi advises; the owner decides), words that suggest the satellite data is live (it is yearly), or any water saving we did not measure.
