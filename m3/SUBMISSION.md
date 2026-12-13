# Milestone 3 submission draft: Saqi (Track 1, Environment)

Lane 5 fills the brackets from `docs/proof/testers/` on 15 December; Lane 1 checks every sentence against a record and submits. Delete any sentence a record does not back.

The dashboard form has three fields, in English: (1) the repository; (2) what works and who tested it, where the Working core, Who tried it and What we learned paragraphs go; (3) a link that shows it working, where the Recording link goes, with the live demo as a second link.

---

**Project:** Saqi. Team Visionary. Track 1, Environment.

**Repository:** https://github.com/Kazemkhani/kestrel-a (public)

**Working core.** Saqi tells the person who waters a date farm near Mezaira'a how long to run each irrigation line today, in his language. He can hear it by phone (any phone, no app; Urdu, Bengali, Malayalam, Gulf Arabic or English) or ask it in the browser (Talk to Saqi, which also speaks Hindi). The farm owner gets a farm card. The minutes come from our calculator; the voice model never makes up a number. The demonstration uses stand-in farm F-00, whose inputs are invented: STAND-IN DATA, NOT A RESULT. This is a simulation: the place is real, the farm inputs are invented. Models, data and assumptions are in `docs/METHOD.md` and `docs/MODELS.md`; libraries in `LIBRARIES.md`.

**Who tried it.** [N] people tried Saqi themselves between [date] and [date]:

- [T1-01]: [role, town, in their words], [route: for example "Saqi called them"], in [language].
- [T1-02]: [role, town], [route], in [language].
- [add rows]

**Recording.** [link] Recorded on [date]. Not live. It shows [T1-0N] asking Saqi for today's minutes [by phone / in the browser] and hearing the answer.

**Written feedback.** Kept in the repository, in `docs/proof/testers/`: one record per tester, in their own words, saying who they are and how they relate to watering date palms. Names appear only where the tester agreed.

**What we learned and will change before 19 December.** [one or two sentences from the records, for example "Two testers wanted the minutes said twice; we are adding a repeat."]

Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.

---

## Checklist before pressing submit (Lane 1)

- [ ] At least 2 testers, none on the team (anywhere is fine)
- [ ] Each tester has written feedback that says who they are and how they relate to the problem
- [ ] At least one recording, labelled with its date, no phone number visible
- [ ] Every route stated is the route used
- [ ] No name, number or nationality in the repository
- [ ] `bash scripts/gates.sh` ends ALL GATES PASS on main
- [ ] `git log --format='%an %ae' | sort -u` shows only team members
- [ ] Screenshot of the dashboard confirmation saved to `docs/proof/`
