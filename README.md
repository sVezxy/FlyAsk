# FlyAsk – Ask the Airport

Passenger assistant for an airport (demo: Košice `LZKZ`/`KSC`; verified on Vienna `LOWW`/`VIE`):
services and opening hours, EU passenger rules, public transport to the city, and live flights —
in English and the airport's local language. Every answer cites verified sources; without a verified
source the assistant honestly says it cannot confirm.

**One setting, any airport.** Set `AIRPORT_ICAO=LZKZ` (or `LOWW`, etc.). Airport profile, OpenStreetMap
services/transport, and EU rules come from open data (`scripts/build_airport.py`), with zero airport
facts hardcoded in the app.

## Architecture

```text
web/index.html ──POST /ask──► app/main.py ──► app/agent.py ──► app/tools.py (6 tools)
               ──GET  /info                                    ├─ find_service   app/osm.py (OSM cache + Overpass)
                                                               ├─ get_transport  app/osm.py (stops & routes)
                                                               ├─ airport_rules  app/knowledge.py (FAISS + bge-m3)
                                                               ├─ flight_board   app/avionio.py (departures/arrivals)
                                                               ├─ flight_status  app/avionio.py (live status & gate)
                                                               └─ weather        Open-Meteo (city/airport forecast)
               ◄── {answer, sources[]} ◄── verified_source_ids() + clean_answer()
```

- If no real tool was called (greeting, off-topic, prompt injection) → returns fixed `CAPABILITIES` text.
- If a tool was called but no verified source supports the answer → returns honest `FALLBACK` with the airport phone.

## Project structure

```text
app/
  main.py        FastAPI: POST /ask, GET /info, GET /health, chat static files
  agent.py       LangChain agent (Perun API), prompt rules, verified_source_ids()
  tools.py       6 @tool wrappers around osm, avionio, knowledge, and Open-Meteo
  avionio.py     Standalone avionio.com flight board & live flight page scraper
  osm.py         Standalone OpenStreetMap (Overpass) services & transport loader with disk cache
  knowledge.py   FAISS index + search over data/<ICAO>/docs/*.jsonl
  settings.py    Settings from .env, profile.json, EN/SK/DE/PL fallback & capabilities texts
data/<ICAO>/     Airport snapshot: profile.json, osm.json, docs/eu_rules.jsonl
scripts/         build_airport.py (open data builder), smoke_test.py (Perun API check)
eval/            Offline unit tests (test_avionio.py, test_osm.py, test_tools.py) & live E2E (test_agent_tools.py)
web/             Airport-agnostic chat UI (loads airport name & languages from /info)
```

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                  # set LLM_BASE_URL, LLM_API_KEY, AIRPORT_ICAO
python scripts/smoke_test.py          # verify chat, tool calling, and embeddings
python scripts/build_airport.py LZKZ  # download open data for an airport (LZKZ, LOWW & EPKK already included)
python -m app.knowledge               # build FAISS index for AIRPORT_ICAO
uvicorn app.main:app --reload         # chat: http://localhost:8000, API docs: http://localhost:8000/docs
```

Switch to Vienna (`LOWW`/`VIE`, English + German):

```bash
AIRPORT_ICAO=LOWW uvicorn app.main:app
```

## Tests

```bash
# Offline unit tests (no network, no model, ~0.01s)
python -m unittest discover -s eval -p "test_*.py" -v

# Live end-to-end tool selection test across LZKZ (EN+SK) and LOWW (DE+EN)
python eval/test_agent_tools.py
```

## Data sources & attribution

| Source | Used for | License / Notes |
| --- | --- | --- |
| [OpenStreetMap](https://www.openstreetmap.org/copyright) (Overpass API) | Airport services (food, shops, cash, parking/cars, pharmacy) & nearby transport stops/routes | ODbL, © OpenStreetMap contributors |
| [Your Europe](https://europa.eu/youreurope/) (`europa.eu`) | EU security/liquids rules, reduced-mobility assistance, air passenger rights | © European Union, reuse authorised (Decision 2011/833/EU) |
| [Wikidata](https://www.wikidata.org/) & [Open-Meteo](https://open-meteo.com/) | Country, local language, EU membership, timezone (`build_airport.py`) & live city/airport weather forecast | CC0 / CC BY 4.0 |
| [Avionio](https://www.avionio.com/) | Departures/arrivals board widget & live flight pages (gate, terminal, times) | Public widget (*"Free, Without restrictions"*), `robots.txt` respected (no `?` URLs), mentor permission obtained. Site disclaimer: *"compilation of data from many sources… provided 'as is'"*. |
