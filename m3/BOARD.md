# Requirements board: Saqi (Track 1)

Status on **13 December 2026**, read from the repository and the organisers' emails of 10 December. Owners edit their own rows: change the status word and the evidence column, add a dated line in your `coordination/lane-N.md`. Status words: `DONE`, `DOING`, `TODO`, `BLOCKED`.

## Milestone 3 (pass or fail, closes 15 December 23:59 UAE time)

| # | Requirement (organisers' words, shortened) | Owner | Status | Evidence or next step |
|---|---|---|---|---|
| M3.1 | Working core | Lane 1 Amir | DONE | Morning line API and page, farm card, Talk to Saqi (browser), Saqi phone line. `bash scripts/gates.sh` ends ALL GATES PASS on main |
| M3.2 | At least 2 real people tried it themselves | Lane 5 Piyusha, with Lanes 2, 3, 4 | TODO | Zero recorded. Aim for 4 so that 2 survive no-shows. See `TEST-PLAN.md` |
| M3.3 | Short recording of the core being used | Lane 5 Piyusha | TODO | One clip per tester, 60 to 120 seconds. Upload unlisted, link from `docs/proof/` |
| M3.4 | Written feedback from each tester: who they are and how they relate to the problem | Lane 5 Piyusha | TODO | `FEEDBACK-FORM.md`. Signed copy to the dashboard, coded copy in `docs/proof/` |
| M3.5 | Testers anywhere (organisers, 13 December); Al Dhafra or target users are stronger | Lane 5 Piyusha | TODO | Target: at least one farm worker or farm owner. Others: anyone who knows date farms, anywhere |
| M3.6 | Repository public | Lane 1 Amir | DONE | Public on GitHub |
| M3.7 | Every commit from a registered team member | Lane 1 Amir | DOING | Check `git log --format='%an %ae' \| sort -u` before submitting; bot pull requests (ImgBot #1) stay unmerged |
| M3.8 | Simulations and stand-ins stated, with models, data and assumptions | Lane 2 Mustafo | DONE | `docs/METHOD.md`, `docs/MODELS.md`, stand-in farm F-00 labelled on every screen and call |
| M3.9 | Libraries listed | Lane 1 Amir | DONE | `LIBRARIES.md` |
| M3.10 | Submitted on the dashboard before the deadline | Lane 1 Amir | TODO | `SUBMISSION.md`. Target 15 December 21:00, not 23:59 |

## Final freeze (19 December 23:59 UAE time; judging 21 to 23 December)

| # | Requirement | Owner | Status | Evidence or next step |
|---|---|---|---|---|
| F.1 | Licence chosen and committed before the freeze | Lane 1 Amir | TODO | `LICENSE-PENDING.md` recommends MIT. Replace with `LICENSE` |
| F.2 | Repository is what gets judged as at the freeze; later changes only in clearly dated commits | Lane 1 Amir | TODO | Freeze tag `final-2026-12-19` on main |
| F.3 | Partnership bonus (up to 10 points): an email or letter from an entity serving Al Dhafra, specific to Saqi | Lane 5 Piyusha | TODO | Organisers do not arrange introductions. Store the letter in `docs/proof/` with the sender's permission |
| F.4 | Pitch and demo ready for Liwa, 27 December (Track 1 day) | Lane 5 Piyusha | TODO | After 19 December |
| F.5 | Outbound call opening fixed (found 10 December) | Lane 2 Mustafo | DONE | 13 December: patch applied and synced. Prompt also changed so Saqi asks its two questions before hanging up and no longer says a problem "has been noted". `python3 phone/test_sim.py` gives SIM OK 3/3, with a new `outbound_yes` caller (AGENT.md S5). The four language presets still carry the old opening (S2) |
| F.6 | Every machine translated phone line checked by a native speaker | Lane 5 Piyusha | TODO | Urdu, Bengali, Malayalam, Arabic first messages and the prompt's fixed lines |
| F.7 | Hindi on the phone line, to match Talk to Saqi | Lane 2 Mustafo | TODO | Optional. See `AGENT.md`, section "Gaps" |

## What does not count, so we do not spend time on it

- A teammate testing it. Teammates are not testers.
- A tester watching us use it. The tester must call, tap or speak themselves.
- Simulated calls (`phone/test_sim.py`). They prove the agent works; they are not testers.
- Polish on pages that testers will not touch before 15 December.
