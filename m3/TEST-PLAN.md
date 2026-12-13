# Test plan: real people trying Saqi

Goal: by **15 December 2026, 21:00 UAE time**, at least **2 real people** have tried Saqi themselves, each with a recording and written feedback. Aim for **4 booked**, because some will not answer or will cancel.

## 1. Who counts

| Counts | Does not count |
|---|---|
| Anyone outside the team, anywhere | A teammate, even pretending to be a farmer |
| Strongest: a date farm worker or farm owner in Al Dhafra (Liwa, Mezaira'a, Madinat Zayed) | Someone who only watched us use it |
| Strong: anyone who works on or near farms, sells dates, runs a farm supply shop, or irrigates a garden plot | A simulated caller (`phone/test_sim.py`) |
| Fine: friends or family anywhere who speak Urdu, Bengali, Malayalam, Arabic, Hindi or English | Someone whose session left no record |

The organisers wrote on 13 December that testers can be anywhere, and can test in person, on a video call or by a live link.

The organisers confirmed (10 December) that remote phone tests count, and that prototypes and stand-ins count if we say so.

### Where to find them, in order of strength

1. Farm workers and owners anyone on the team already knows, or knows through one person. Ask the person you know to introduce us; never cold-call a stranger's number.
2. Date sellers and farm suppliers in Liwa or Madinat Zayed, by phone through someone who knows them.
3. University staff and students from Al Dhafra families (ask around class groups, with permission).
4. People in your own building or family who speak one of Saqi's languages and have worked on any farm.

**Recruitment message** (send it yourself, from your own phone, to someone you know):

> Hi, I'm on a student team in the Tatweer Hackathon. We built Saqi, a phone voice that tells a date farm worker how long to water each line today, in his language. Could you try it for 5 minutes, by phone or in person, and tell us honestly what you think? We record your voice only if you agree, and we never publish your name or number.

## 2. What each tester tries (the core, not everything)

Pick one route per tester. Write the route down; we must state it truthfully later.

| Route | What the tester does | Needs |
|---|---|---|
| **A. In person, Talk to Saqi** | Opens the Saqi page on their own phone, taps Talk to Saqi, asks "how long do I water today?" in their language, then opens the farm card | The deployed site; the tester's phone with data |
| **B. Phone, they call Saqi** | Dials the Saqi phone line and asks the same question | The number assigned in ElevenLabs. It is a US number, so the call costs the tester an international rate. Offer route C instead |
| **C. Phone, Saqi calls them** | Agrees to one call; Mustafo or Amir runs `m3/tools/place_test_call.py`; the tester answers and talks to Saqi | Amir's yes to place the call; the tester's spoken or written agreement; the outbound opening patch applied (see `AGENT.md`) |
| **D. Remote, browser** | Same as A, over a video call, sharing their screen | A video call app the tester already uses |

Route A or C gives the best recording. Route C is the one that matches a worker without a smartphone, which is our story.

## 3. Consent, before anything else

Read this aloud (or send it in writing) and wait for a clear yes. Put the answer in the record.

> This is a student prototype for the Tatweer Hackathon. It uses an invented farm, not yours, so the minutes are not advice for your farm. With your agreement we record this session: [your screen / your voice on the call]. We use the recording only for the hackathon judges. We never publish your name, your face or your phone number. You can stop at any time. Do you agree to try it and to be recorded?

Arabic version (machine translated, not yet checked by a native speaker):

> هذا نموذج أولي من فريق طلابي في هاكاثون تطوير. يستخدم مزرعة مُتخيَّلة وليست مزرعتك، فالدقائق ليست نصيحة لمزرعتك. بموافقتك نسجّل هذه الجلسة: [شاشتك / صوتك في المكالمة]. نستخدم التسجيل للحكّام فقط. لا ننشر اسمك ولا وجهك ولا رقم هاتفك. يمكنك التوقف في أي وقت. هل توافق على التجربة والتسجيل؟

If they agree to try but not to be recorded: run the session, take written feedback, and say in the record "not recorded, tester declined". Their test still counts; we need a recording from at least one other tester.

## 4. Session script (10 minutes)

1. **Who are you** (1 minute). Ask, and write their answers on the form: what they do, where, how long, and how watering is decided where they work. Do not ask for their name in the recording.
2. **Hand over** (30 seconds). "Ask it how long to water today, in whatever language you like." Then stop talking. Do not help unless they are stuck for 20 seconds.
3. **Let them use it** (3 to 5 minutes). Watch for: did they understand the minutes; did the language switch work; did they trust it; where did they hesitate.
4. **Two follow-up tasks if time allows**: ask about yesterday ("did I flush this week?"), and on route A, open the farm card.
5. **Debrief** (3 minutes), in their words:
   - What did Saqi tell you to do?
   - Would this change how long water runs where you work? Why or why not?
   - Who decides the watering there today, and would they listen to this?
   - What was confusing or wrong?
   - Would you use it again tomorrow morning?
6. **Written feedback**: hand over `FEEDBACK-FORM.md` (printed, or as a message). They write or dictate it in their own language. If they dictate, read it back and let them correct it.

## 5. Recording

Milestone 3 asks for "a short recording of the core being used". One clip per tester is best; one good clip in total is the minimum.

- **Route A or D**: screen record the tester's phone (iPhone: Control Centre, Screen Recording, long press for microphone on; Android: Quick Settings, Screen recorder, with audio). Or film their hands and screen from behind with a second phone. No faces.
- **Route B or C**: the call audio is kept in the ElevenLabs conversation history. Download it there (Conversations, the call, audio) only for a tester who agreed. Pair it with a screen recording of the ElevenLabs conversation page or the team laptop showing the live transcript.
- **Length**: 60 to 120 seconds, trimmed to the moment they ask and hear the minutes.
- **Never visible**: phone numbers (crop the caller line), names, faces unless the tester asked to be shown, notifications.
- **Label** on the video or in its description: "Recorded on <date>. Not live. Stand-in farm F-00: STAND-IN DATA, NOT A RESULT."
- **Storage**: upload to the team Google Drive folder or YouTube as unlisted. Do not commit video to git (the guard blocks files over 5 MB). Link it from the tester record.

## 6. Privacy rules

- Each tester gets a code: `T1-01`, `T1-02` and so on (T1 is Track 1).
- In the repository: code, role, place at town level, language, route, date, the link, their feedback text without their name. Nothing else.
- Their name and signature go only on the copy uploaded to the organisers' dashboard, and only if they agreed.
- Never write a tester's phone number anywhere in the repository, coordination files or commit messages. The call tool does not write it.
- Never say a tester's nationality. Say their language.

## 7. Filing a session (same day)

1. Copy the tester record from `FEEDBACK-FORM.md` into `docs/proof/testers/T1-0N.md` (Lane 5 owns `docs/proof/`; other lanes send it to Piyusha or add it with her yes).
2. Add the recording link and the written feedback.
3. Update rows M3.2 to M3.5 in `m3/BOARD.md`.
4. Add a line to your `coordination/lane-N.md`: `2026-12-14 16:20 TO ALL: T1-02 done, route C, recorded, feedback filed.`
5. Run `bash scripts/gates.sh` before you push; the guard catches a stray phone number.

## 8. What we write about the tests (and what we never write)

| We write | We never write |
|---|---|
| "Two people tried Saqi themselves: a farm worker near Liwa by phone, and a date seller in Madinat Zayed in person." | "Tested with farmers" if only one was a farmer |
| "Tested by phone (Saqi called them)" | "Tested in the field" for a remote test |
| "They said the minutes were clear" (their words) | Any water saving, since we did not measure one |
| "Stand-in farm F-00; the minutes are not for their farm" | Any result from the stand-in farm as if it were theirs |
