# Ask the Airport – Košice ✈️

Passenger assistant for Košice Airport (KSC): services and opening hours, airport rules,
public transport, in English and Slovak. Every answer cites its sources;
without a verified source the assistant says it doesn't know.

## How it works

```
web/index.html ──POST /ask──► app/api.py ──► app/agent.py ──► app/tools/*
                                                              ├─ find_service        (services, opening hours)
                                                              ├─ airport_rules       (security, liquids, luggage)
                                                              ├─ airport_info        (terminal, Wi-Fi, address)
                                                              ├─ next_departures     (timetable, data/transport.json)
                                                              └─ how_to_get_to_city  (line, stop, travel time)
               ◄── {answer, sources[]} ◄── app/verify.py: only sources really returned by tools
```

If no verified source remains, the answer is replaced by an honest "I don't know".

## Project structure

```
app/
  config.py      settings (.env)               api.py      POST /ask, serves the chat
  agent.py       model + prompt + tools        verify.py   source verification
  sources.py     documents + source registry   messages.py fixed texts EN/SK
  kb.py          FAISS search by category      ingest.py   python -m app.ingest
  tools/         one file per core requirement (see app/tools/__init__.py for the contract)
data/
  docs/*.jsonl   knowledge, one file per source   raw/   downloaded data as-is
  transport.json departures from the airport stop (scripts/parse_dpmk.py)
scripts/         fetch_osm.py, parse_dpmk.py, smoke_test.py
web/             chat UI
eval/            test questions + runner
```

## Run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # LLM_BASE_URL + LLM_API_KEY of the local API
python scripts/smoke_test.py  # check chat, tool calling, embeddings
python -m app.ingest          # build the search index
uvicorn app.api:app           # chat: http://localhost:8000, API: http://localhost:8000/docs
```

API:

```bash
curl -X POST localhost:8000/ask -H 'Content-Type: application/json' \
  -d '{"question": "Is there a pharmacy?", "lang": "en"}'
```

Tests: `python eval/run_eval.py` (server must be running).

## Knowledge data

One file per source in `data/docs/` (e.g. `osm.jsonl`, `eu_rules.jsonl`), one JSON object per line:

```json
{"id": "osm-node-123", "category": "service", "airport": "KSC", "title": "...", "text": "...",
 "url": "https://...", "updated": "2026-11-28", "license": "ODbL", "lang": "en"}
```

Required: `id` (unique), `category` (service | rule | transport | airport | passenger_rights),
`title`, `text`, `url`, `updated`, `license`. Optional: `airport`, `lang`, `valid_from`, `valid_to`.
After changing data: `python -m app.ingest`, then restart the server.

## Extending

- **New data source** → new file in `data/docs/`, re-run ingest.
- **New tool** → new file in `app/tools/`, register it in `TOOLS` (`app/tools/__init__.py`).
  Facts must start with a `[source-id]`; ids not from `data/docs` go into the file's `SOURCES`.
- **New language** → `LANGUAGES` in `app/config.py` + texts in `app/messages.py`.
- **New airport** → entry in `AIRPORT` config + documents with that `airport` value.

## Data sources & attribution

| Source | Used for | License |
|---|---|---|
| OpenStreetMap (Overpass API) | services, opening hours | ODbL, © OpenStreetMap contributors |
| Cestovný poriadok MHD – Mesto Košice / DPMK | public transport timetable | CC BY 4.0 |
| TODO: EUR-Lex / Your Europe | rules, passenger rights | © European Union, reuse with attribution |

Derived data from CC BY-SA / ODbL sources is shared under the same license.

## Team HungrySeed
