# Saqi: Milestone 3 execution pack

Everything the team needs to pass Milestone 3 (closes **15 December 2026, 23:59 UAE time**) and then to be ready for the final repository freeze (**19 December 2026, 23:59 UAE time**). Track 1, Environment. Team Visionary.

Milestone 3 is pass or fail. The organisers asked for three things, and nothing else:

1. **A working core.** Ours exists: the morning line (minutes per line and the flush day), the farm card, Talk to Saqi in the browser and the Saqi phone line.
2. **Tested with at least 2 real people who tried it themselves**, in person or remotely. Watching a demo does not count.
3. **A short recording of the core being used, and written feedback from each tester** saying who they are and how they relate to the problem.

The code is not the risk. **Testers, recordings and written feedback are the risk**, and on 13 December we have none recorded. Read `RUN-PLAN.md` first.

## The form (organisers, 13 December)

Each track has its own form, in English. It asks for three things: the repository; what works and who tested it (2 or more real people outside the team, a role is enough, and what we learned); and a link that shows it working (a video, a live demo or a page in the repository). Testers can be anywhere. Any team member can submit, and the last save counts, so one named person saves each form.

## Start here

Each teammate: open `PROMPTS.md` and take your block.


| If you are | Read | Then do |
|---|---|---|
| Anyone on the team | `RUN-PLAN.md` | Take your rows for today |
| Recruiting or running a tester | `TEST-PLAN.md`, `FEEDBACK-FORM.md` | Book a tester, run the session, file the record |
| Running a phone test on the working line | `TWILIO.md` | Run `python3 m3/tools/preflight.py` before each session |
| Improving the voice agent | `AGENT.md` | Pick from the suggested changes; the patch for the outbound opening is ready |
| Submitting (one named person per track) | `SUBMISSION.md`, `BOARD.md` | Tick every row, then submit on the dashboard |

## Files

| File | What it is |
|---|---|
| `BOARD.md` | Every Milestone 3 and final requirement, with owner, status and evidence |
| `TEST-PLAN.md` | Who counts as a tester, how to run a session in person or by phone, consent, recording, privacy |
| `FEEDBACK-FORM.md` | The written feedback form (English and Arabic) and the tester record we keep in the repository |
| `TWILIO.md` | How to use the working Twilio line for tester calls, the call test matrix, and suggested changes |
| `AGENT.md` | Review of the working ElevenLabs agent and suggested changes: first message, flows, edge cases, evaluation tests |
| `RUN-PLAN.md` | Hour by hour plan to 15 December 23:59, then to 19 December, with risks and fallbacks |
| `SUBMISSION.md` | Draft text for the Milestone 3 dashboard |
| `PROMPTS.md` | One paste-in prompt per teammate, working from main |
| `.env.example` | Names of every variable the phone tools read. Never values. |
| `tools/preflight.py` | Read-only check of Twilio, ElevenLabs, the agent, the number and the deployed tools. Places no call. |
| `tools/place_test_call.py` | One consented test call, then a record without the phone number or transcript |
| `tools/pack.py` | Rebuilds `dist/saqi-m3-pack.zip` from this folder |
| `patches/phone-outbound-opening.patch` | The fix for the outbound call opening found on 10 December, ready to apply |
| `dist/saqi-m3-pack.zip` | This folder as one zip, for anyone who wants it offline |

## Ground rules that apply to every file here

- No phone numbers, names of workers, keys or tokens in the repository. `scripts/guard.py` fails the build if a phone number or key lands here.
- Every number we show that is not measured says "we estimate". Stand-in data says "STAND-IN DATA, NOT A RESULT".
- We say how a tester tried Saqi (in person, by phone, in the browser). We never say a route we did not use.
- Placing a call or spending Twilio or ElevenLabs credit needs Amir's yes. The tools here refuse to call without `--yes`.
- Only Lane 1 submits on the dashboard.

Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.
