# Saqi: for the judges

Saqi (ساقي, "the one who gives water") is an AI irrigation service for the date farms of Al Dhafra. Each morning it works out how long each irrigation line on a farm should run that day, then tells the farm worker in his own language, by an ordinary phone call. He needs no app, no smartphone and no mobile data. The farm owner gets one page with the week's plan.

Track 1, Environment. Team Visionary. Student prototype for the Tatweer Hackathon, Edition 2. Not a service of any government body, the festival or the sponsor.

## 1. See it working

| What | Where |
| --- | --- |
| The live site, with the film and the farm's digital twin | https://saqi.amirkazemkhani.com/ |
| Talk to Saqi in the browser (ask for today's minutes, by voice) | the "Talk to Saqi" button on the live site |
| The phone agent, its spec and its simulated calls | [`phone/README.md`](phone/README.md), transcripts in [`phone/test-results/`](phone/test-results/) |
| How the minutes are worked out | [`docs/METHOD.md`](docs/METHOD.md), [`docs/MODELS.md`](docs/MODELS.md), [`docs/SOURCES.md`](docs/SOURCES.md) |

## 2. How it works

```mermaid
flowchart LR
  weather["Today's weather"] --> calc
  fao["FAO crop guidance for date palms"] --> calc
  farm["The farm's measured water flow, per line"] --> calc
  calc["Saqi calculator (our code, FastAPI on Google Cloud Run)"] --> tools["Webhook tools: get_morning_line, get_farm_history"]
  tools --> agent["ElevenLabs voice agent"]
  agent --> phone["Phone call to the worker, in his language"]
  agent --> web["Talk to Saqi in the browser"]
  calc --> card["One-page farm card for the owner"]
```

## 3. Where the AI is

An AI voice agent speaks with the worker in his language (Urdu, Bengali, Malayalam, Gulf Arabic or English; Hindi in the browser) and answers his questions. The numbers it says always come from our calculator through its tools, so the voice model never invents a watering time. If Saqi cannot work out today's time, it tells the worker to water as usual and to tell the owner.

## 4. What is real, and what is sample or simulated

| Part | Status |
| --- | --- |
| Live site, Talk to Saqi, the calculator and its tools | **Live** at saqi.amirkazemkhani.com |
| Farm F-00 | **Stand-in** farm: the place is real, the farm inputs are invented, and every screen and call says so |
| Phone agent | **Real agent**, tested with **simulated** callers ([`phone/test-results/`](phone/test-results/)) |
| Palm vigour | From Landsat satellite images; it is not a salt measurement |

## 5. Real people

At Milestone 3, three farm workers each tested Saqi in their own language: Malayalam, Hindi and Urdu. Some of the first Malayalam wording was unclear; we corrected it and tested again in all three languages. Many workers have no smartphone or mobile data, which is why Saqi works through an ordinary phone call.

## 6. Run it

```
uv sync
uv run uvicorn server.app:app --port 8080   # then open http://localhost:8080/healthz
bash scripts/gates.sh                       # last line ALL GATES PASS
```

Licence: MIT ([`LICENSE`](LICENSE)).
