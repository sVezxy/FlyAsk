"""Tools the agent can call. Every tool output starts facts with a [source-id]."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

import requests
from langchain.tools import tool

from app import kb
from app.config import AIRPORT_ICAO, AIRPORT_TZ, TRANSPORT_PATH

NO_DATA = 'NO_RELEVANT_DATA'


@tool
def kb_search(query: str) -> str:
    """Search verified airport information: services, shops, food, pharmacy, lounges,
    Wi-Fi, left luggage, reduced-mobility assistance, opening hours and airport rules
    (security, liquids, luggage).
    Returns passages prefixed with source ids in [brackets], or NO_RELEVANT_DATA."""
    hits = kb.search(query)
    if not hits:
        return NO_DATA
    return '\n\n'.join(
        f"[{doc.metadata['id']}] (updated {doc.metadata['updated']}) {doc.page_content}"
        for doc, _ in hits
    )


@tool
def next_departures(limit: int = 5) -> str:
    """Next public transport departures from the airport to the city centre."""
    try:
        with open(TRANSPORT_PATH, encoding='utf-8') as f:
            departures = json.load(f)  # [{"time": "14:05", "line": "23", "to": "..."}]
    except FileNotFoundError:
        return NO_DATA
    now = datetime.now(ZoneInfo(AIRPORT_TZ)).strftime('%H:%M')
    # TODO: weekday / weekend / holiday timetables
    upcoming = [d for d in departures if d['time'] >= now][:limit]
    if not upcoming:
        return NO_DATA
    lines = [f"{d['time']} line {d['line']} -> {d['to']}" for d in upcoming]
    return '[gtfs-timetable] Next departures:\n' + '\n'.join(lines)


# ---------- Bonus levels: write the tool here, then add it to TOOLS ----------

@tool
def airport_weather() -> str:  # Level 3
    """Current aviation weather (METAR) at the airport. Useful for delay-related questions."""
    try:
        r = requests.get(
            'https://aviationweather.gov/api/data/metar',
            params={'ids': AIRPORT_ICAO, 'format': 'json'},
            timeout=10,
        )
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError):
        return NO_DATA
    if not data:
        return NO_DATA
    return f"[awc-metar] {data[0].get('rawOb', '')}"


# Core tools. Bonus levels: append e.g. airport_weather (L3), flight_status (L2).
TOOLS = [kb_search, next_departures]
