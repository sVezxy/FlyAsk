# FlyAsk – Ask the Airport ✈️

Passenger assistant for an airport (demo: Košice, KSC): services and opening hours, rules,
public transport, in English and the local language. Every answer cites its sources;
without a verified source the assistant says it doesn't know.

**One setting, any airport.** The airport is chosen by its ICAO code (`AIRPORT_ICAO=LZKZ`).
Everything else — name, phone, coordinates, time zone, local language, services, bus lines,
EU rules — is downloaded from open data by `scripts/build_airport.py`. No airport facts in the code.

## How it works

```
frontend/, web/ ─POST /ask──► app/main.py ──► app/agent.py ──► app/tools.py
                                                               ├─ find_service        services, hours, Wi-Fi, family,
                                                               │                      accessibility, airport contact (OSM)
                                                               ├─ airport_rules       EU rules: liquids, luggage, assistance,
                                                               │                      passenger rights (Your Europe)
                                                               ├─ how_to_get_to_city  stops and lines near the terminal (OSM)
                                                               ├─ next_departures     timetable (city adapter, if any)
                                                               └─ weather             forecast (Open-Meteo, live)
               ◄── {answer, sources[], widgets[]} ◄── agent.py: only sources really returned by tools
```

If no verified source remains, the answer is replaced by an honest "I don't know" + the airport's phone.

## Project structure

```
app/
  main.py        FastAPI: POST /ask, /health, /api/v1 (routes/), frontend at /, old chat at /chat/
  agent.py       model, prompt, source verification
  tools.py       the agent's tools (one per core requirement)
  knowledge.py   documents, FAISS index, search by category
  settings.py    settings from .env, airport profile, fixed texts EN/SK
  routes/v1/     /api/v1: airports, live board, flights (avionio), rules (database)
  core/, models/ database settings and SQLAlchemy models (see "Database")
  service/       OSM -> database daily sync, CSV import
data/<ICAO>/     everything about one airport (scripts/build_airport.py)
  profile.json   name, IATA, phone, coordinates, time zone, language
  osm.json       OpenStreetMap snapshot: services, terminal, stops, lines
  docs/*.jsonl   knowledge for search, one file per source (EU rules, timetable summary)
  transport.json departures (only where a city adapter exists, e.g. scripts/parse_dpmk.py)
data/manual/     records.csv: hand-written rules and passenger rights with sources
scripts/         build_airport.py, parse_dpmk.py, smoke_test.py, seed.py, import_osm.py, import_manual.py
alembic/         database migrations
frontend/        web UI (from the Figma design), see "Frontend" below
web/             old chat page, served at /chat/
eval/            test questions + runner, offline tool tests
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

## Database

PostgreSQL (Docker) for static data; live flight data stays in memory (avionio cache).

```bash
docker compose up -d                 # PostgreSQL
alembic upgrade head                 # create tables
python -m scripts.seed               # countries + airports shown on the site
python -m scripts.import_osm         # OSM services -> services table (the server also re-syncs daily)
python -m scripts.import_manual      # data/manual/records.csv -> rules, then exports
                                     # data/<ICAO>/docs/curated_rules.jsonl for the agent
```

Tables: `sources` (every fact links to one), `countries`, `airports`, `services` (OSM + manual),
`rules` (EU / country / airport scope, rules and passenger rights). `OSM_SYNC_ENABLED=false` in `.env`
turns the daily sync off. Endpoint: `GET /api/v1/airports/{iata}/rules?category=`.

## Run

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                  # LLM_BASE_URL + LLM_API_KEY of the local API, AIRPORT_ICAO
python scripts/smoke_test.py          # check chat, tool calling, embeddings
python scripts/build_airport.py LZKZ  # download the airport's open data
python scripts/parse_dpmk.py          # Košice only: bus timetable
python -m app.knowledge               # build the search index
uvicorn app.main:app                  # site: http://localhost:8000, chat: /chat/, API: /docs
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

Tests: `python eval/test_tools.py` (offline) and `python eval/run_eval.py` (server must be running).

## Another airport

```bash
python scripts/build_airport.py LOWW
AIRPORT_ICAO=LOWW python -m app.knowledge
AIRPORT_ICAO=LOWW uvicorn app.main:app
```

Works at once: services and hours, Wi-Fi, family, accessibility, contact, stops and lines,
EU rules in English + the local language, weather. Exact departure times need a timetable
adapter for that city (every city publishes timetables differently); without it the assistant
says it doesn't know. Fixed texts ("I don't know") exist in EN and SK; other languages get English.

## Knowledge data

One file per source in `data/<ICAO>/docs/`, one JSON object per line:

```json
{"id": "eu-luggage-restrictions-en-0", "category": "rule", "title": "...", "text": "...",
 "url": "https://...", "updated": "2026-11-28", "license": "...", "lang": "en"}
```

Required: `id` (unique), `category` (rule | transport), `title`, `text`, `url`, `updated`, `license`.
After changing data: `python -m app.knowledge`, then restart the server.

## Data sources & attribution

| Source | Used for | License |
|---|---|---|
| [OpenStreetMap](https://www.openstreetmap.org/copyright) via Overpass API | airport profile, services and opening hours, Wi-Fi, accessibility, family, stops and lines | ODbL, © OpenStreetMap contributors |
| [Wikidata](https://www.wikidata.org/) | country, local language, EU membership | CC0 |
| [Open-Meteo.com](https://open-meteo.com/) | time zone, weather forecast (live) | CC BY 4.0 |
| [Your Europe](https://europa.eu/youreurope/) (europa.eu) | liquids and luggage rules, assistance for reduced mobility, air passenger rights | © European Union, reuse authorised (Decision 2011/833/EU) |
| Cestovný poriadok MHD – Mesto Košice / DPMK, [opendata.kosice.sk](https://opendata.kosice.sk/datasets/cestovn%C3%BD-poriadok-mhd) | Košice bus timetable. ⚠️ valid 2022-03-15 – 2023-12-31, the assistant warns about it | CC BY 4.0 |

Not used: `data/LZKZ/unused/ksc_rules.jsonl` (an earlier manual summary of the airport website),
kept only for reference. Derived data from ODbL sources is shared under the same license.

## Team Prompt&Pray
