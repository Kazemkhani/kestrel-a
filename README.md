# Saqi (ساقي, the one who gives water)

Judges: start with [`JUDGES.md`](JUDGES.md).

Saqi tells the date farm worker near Mezaira'a, Liwa, each morning and in his own language how long to run the water, and gives the owner one page on how his palms have done since the 1980s.

Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.

## Four rules every screen keeps

1. The demo farm (Al Mariah farm, code F-00, invented) says so in one small footer line: "Demo farm for the Tatweer Hackathon; today's minutes follow the live weather." The API and data files keep the label STAND-IN DATA, NOT A RESULT.
2. Every number says whether it was measured or is an estimate, with its unit and source. The two are never combined into one number.
3. Palm vigour comes from Landsat (satellite). It is not a salt measurement.
4. Saqi advises. The owner decides.

## Run it

- Install: `uv sync`
- Serve: `uv run uvicorn server.app:app --port 8080`, then open http://localhost:8080/healthz
- Gates: `bash scripts/gates.sh` (read its last line)

## Where things are

- `docs/CONTRACT.md`: the frozen data contract every file follows
- `docs/LANES.md`: who owns which folder
- `docs/SOURCES.md`: data credits and the terms each was read under
- `vendor/`: unmodified third-party files, each with its licence

## Licence

MIT: see `LICENSE`. Every submission is open sourced.
