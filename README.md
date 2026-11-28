# Ask the Airport – Košice ✈️

Passenger assistant for Košice Airport (KSC): services and opening hours, airport rules,
public transport, in English and Slovak. Every answer cites its sources;
without a verified source the assistant says it doesn't know.

## How it works

```
frontend/ ─────POST /ask──► app/api.py ──► app/agent.py ──► app/tools/*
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
frontend/        web UI (from the Figma design), see "Frontend" below
web/             old chat UI, served at /chat/
eval/            test questions + runner
```

## Frontend

Plain HTML/CSS/JS (ES modules, no build step), served by FastAPI: `frontend/` at `/`, the old chat UI (`web/`) at `/chat/`.
Design: Figma file "FlyAsk" (landing + airport page).

```
frontend/
  index.html          landing: airport + flight search, popular airports, airport cards
  airport.html        airport page: flight card, tabs (Головна / Послуги / Правила / До міста / Щось пішло не так),
                      live board (departures / arrivals), chat
  css/                base.css (tokens, shared components), landing.css, airport.css
  js/api.js           the ONLY place that talks to the backend
  js/home.js, js/airport.js, js/icons.js
  data/airport-*.json static tab content (services, rules, transport); airport-default.json for airports without curated data
```

Endpoints the frontend uses (all in `frontend/js/api.js`):

| Endpoint | Used for |
|---|---|
| `GET /api/v1/airports` | airport list (search, chips, cards, header, local time) |
| `GET /api/v1/airports/{iata}/board?type=departures\|arrivals` | live board, refreshed every 2 min (= avionio cache TTL) |
| `GET /api/v1/airports/{iata}/flights/{number}` | flight card (checked on the landing before opening the airport page) |
| `GET /api/v1/airports/{iata}/services` | Послуги: places from the database (OpenStreetMap sync) |
| `GET /api/v1/airports/{iata}/rules` | Правила (`kind=rule`) and Щось пішло не так (`kind=passenger_right`) |
| `GET /api/v1/airports/{iata}/transport` | До міста: bus/tram lines from the airport to the city centre, stop to get off |
| `POST /ask {question, lang, flight?}` | chat |

Database tabs fall back to the static `data/airport-*.json` strip when the API fails or has no data,
so the page keeps working without the database (the API answers 503 then).

`lang` is `uk`, `en` or `sk` (language switch, stored in `localStorage`); the backend answers in English for languages it does not support yet.

## Run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # LLM_BASE_URL + LLM_API_KEY of the local API
python scripts/smoke_test.py  # check chat, tool calling, embeddings
python -m app.ingest          # build the search index
uvicorn app.api:app           # chat: http://localhost:8000, API: http://localhost:8000/docs
```

Database (PostgreSQL in Docker):

```bash
docker compose up -d               # port 5432; if a local Postgres uses it: POSTGRES_PORT=5433 in .env
                                   # and DATABASE_URL=postgresql+psycopg2://flyask:flyask@127.0.0.1:5433/flyask
alembic upgrade head
python -m scripts.seed             # countries + airports
python -m scripts.import_manual    # rules from data/manual/records.csv
python -m scripts.import_osm       # services + routes to the city centre (the server also syncs daily)
```

Routes to the city centre (`app/osm.py`, `get_city_routes`): lines (no trains) through stops near the
terminal that pass within 2.5 km of the nearest `place=city`, in the direction away from the airport;
intercity lines (a stop over 60 km away) are skipped.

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
