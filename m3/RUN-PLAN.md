# Run plan: Saqi to Milestone 3 and the final

All times UAE (UTC+4). Milestone 3 closes **Tuesday 15 December, 23:59**. Our own target is **submitted by 21:00 on 15 December**, so a late tester, a slow upload or a dashboard problem does not sink us.

## The constraint that shapes this plan

Amir (Lane 1, the only one who submits) is at another hackathon on Sunday 13 December until about 23:00, at VertiExpo from 14 to 16 December, and has a PhD application due at 17:00 on 15 December. **Testers, recordings and feedback must be owned by Lanes 2 to 5.** Amir's jobs shrink to three: say yes to tester calls, review the submission text, and submit.

## Sunday 13 December

| Time | Who | What | Done when |
|---|---|---|---|
| By 16:00 | Piyusha (Lane 5) | Send the recruitment message (`TEST-PLAN.md` section 1) to at least 8 people across the team's contacts; ask every teammate for 2 names | 8 asked |
| By 16:00 | Mustafo (Lane 2) | Apply `patches/phone-outbound-opening.patch`, `python3 phone/sync.py`, `python3 phone/test_sim.py` (SIM OK), then call test C2 to a teammate | C2 passes |
| By 18:00 | Devina (Lane 3) | Open the deployed site on two phones (iPhone, Android); check Talk to Saqi and the farm card load and speak; note anything broken in `coordination/lane-3.md` | Both phones work |
| By 18:00 | Syed (Lane 4) | Same check for Silah (`kestrel-b/m3/RUN-PLAN.md`); then help recruit for Saqi | Done |
| By 21:00 | Piyusha | Book 4 testers into slots on 14 and 15 December; for each, write route (A, B, C or D), language, who runs it | 4 booked |
| 23:30 | Amir | Read this board; reply yes or no to the tester calls booked for route C | Yes given or not |

## Monday 14 December

| Time | Who | What | Done when |
|---|---|---|---|
| 09:00 | Mustafo | `python3 m3/tools/preflight.py` | PREFLIGHT OK |
| 10:00 to 20:00 | Session owners | Run booked sessions (`TEST-PLAN.md` section 4). Consent first. Record. Written feedback the same session | Record filed the same day |
| Within 2 hours of each session | Session owner | File the tester record (`FEEDBACK-FORM.md`, Part B) and upload the clip unlisted | Row M3.2 to M3.4 updated |
| 21:00 | Piyusha | Count: how many testers done with recording and feedback | Number posted in `coordination/lane-5.md` |
| 21:00 | All | **Gate 1**: if fewer than 2 done, every lane books one more person for the morning of 15 December, from family or friends anywhere, by route A or D | 2 or more done, or extra bookings made |

## Tuesday 15 December (deadline day)

| Time | Who | What | Done when |
|---|---|---|---|
| 09:00 to 13:00 | Session owners | Back-up sessions if Gate 1 failed | 2 or more done |
| By 13:00 | Piyusha | Pick the best clip; trim to 60 to 120 seconds; add the "Recorded on <date>. Not live." label | Clip link ready |
| By 14:00 | Piyusha | Fill `SUBMISSION.md` with real tester codes, roles, routes and links; check every claim against the records | Draft ready for Amir |
| By 14:00 | Mustafo | `bash scripts/gates.sh` on main after the m3 merge | ALL GATES PASS |
| 17:00 to 18:00 | Amir | (After the PhD deadline) read the draft; fix anything untrue | Approved |
| **By 21:00** | Amir | Submit on the dashboard; screenshot the confirmation into `docs/proof/` | Submitted |
| 23:59 | | Deadline | |

## Wednesday 16 to Saturday 19 December (final freeze 19 December, 23:59)

| Day | Who | What |
|---|---|---|
| 16 | Mustafo | Agent changes S2 to S7 from `AGENT.md`, simulations green |
| 16 | Piyusha | Native speaker checks of phone first messages; ask any Al Dhafra entity we spoke to for a project-specific letter (partnership bonus) |
| 17 | Devina | Fix what testers found confusing on the site |
| 18 | Amir | Choose the licence (MIT recommended), replace `LICENSE-PENDING.md` |
| 19, by 20:00 | Amir | Final gates, tag `final-2026-12-19` on main. Later changes only in clearly dated commits |

## Risks and fallbacks

| Risk | Likelihood | Fallback |
|---|---|---|
| Fewer than 2 testers by 14 December evening | High | Gate 1: family and friends anywhere, route A or D. Anyone outside the team counts; Al Dhafra is only stronger |
| A farm worker agrees but has no smartphone | Medium | Route C: Saqi calls him. Needs Amir's yes and the opening patch |
| Tester will not be recorded | Medium | Their test and feedback still count; get the clip from another tester |
| Twilio balance runs out | Low | Check preflight; top up only with Amir's or Mustafo's yes; or switch to route A |
| Deployed site cold or slow | Low | Open it once 2 minutes before the session |
| Phone line fails on the day | Low | Route A in the browser shows the same core |
| Amir cannot submit by 21:00 | Medium | Everything else ready by 14:00 so submission takes 15 minutes; Amir submits from his phone |
| A claim in the submission is not backed by a record | Medium | Piyusha checks each sentence against `docs/proof/testers/` before 14:00 |
