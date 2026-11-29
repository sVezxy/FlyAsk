"""Agent tools wired directly to app/avionio.py, app/osm.py, and app/knowledge.py.

Every tool returns facts prefixed with [source-id] or NO_RELEVANT_DATA, and never
raises exceptions. Dynamic tool sources are registered in TOOL_SOURCES so
app/agent.py can verify every source id the model cites.
"""
from datetime import datetime
import logging
import re
from typing import Literal
from zoneinfo import ZoneInfo

from langchain.tools import tool
import requests

from app import avionio, osm
from app.knowledge import search
from app.settings import AIRPORT

log = logging.getLogger(__name__)

NO_DATA = 'NO_RELEVANT_DATA'
OPEN_METEO_GEOCODE_URL = 'https://geocoding-api.open-meteo.com/v1/search'
OPEN_METEO_FORECAST_URL = 'https://api.open-meteo.com/v1/forecast'

# Dynamic sources added by tools at runtime: source_id -> {title, url, updated}
TOOL_SOURCES: dict[str, dict] = {}

ServiceCategory = Literal[
    'food_and_drinks', 'shops', 'cash', 'parking_and_cars', 'pharmacy'
]
BoardKind = Literal['departures', 'arrivals']


def now_local() -> datetime:
    """Current local time at the configured airport."""
    return datetime.now(ZoneInfo(AIRPORT['tz']))


def _register_source(source_id: str, title: str, url: str, updated: str | None = None) -> str:
    """Register a verifiable source URL in TOOL_SOURCES and return its id."""
    TOOL_SOURCES[source_id] = {'title': title, 'url': url, 'updated': updated}
    return source_id


def _osm_id(source_url: str) -> str:
    """Turn 'https://www.openstreetmap.org/node/123' into 'osm-node-123'."""
    parts = source_url.rstrip('/').split('/')
    return f'osm-{parts[-2]}-{parts[-1]}'


@tool
def find_service(category: ServiceCategory) -> str:
    """Find reliable airport services from OpenStreetMap: food_and_drinks (cafes,
    restaurants, bars), shops, cash (ATM, bank, currency exchange), parking_and_cars
    (parking, car rental, taxi), or pharmacy.
    If opening hours say 'not published', do not invent them.
    Returns places prefixed with [source-id] or NO_RELEVANT_DATA."""
    data = osm.get_services(AIRPORT['icao'], category)
    if not data or not data['items']:
        return NO_DATA

    updated = data.get('updated')
    lines = []
    for item in data['items']:
        sid = _register_source(
            _osm_id(item['source_url']),
            f"OpenStreetMap: {item['name']} (ODbL)",
            item['source_url'],
            updated=updated,
        )
        hours = item['opening_hours'] or 'not published in OpenStreetMap'
        line = f"[{sid}] {item['name']} ({item['subtype']}). Opening hours: {hours}."
        if item['details']:
            line += f" Details: {item['details']}."
        lines.append(line)
    return '\n'.join(lines)


@tool
def get_transport() -> str:
    """Find local public transport stops and bus/train lines near the airport terminal
    (from OpenStreetMap). Does not contain minute-by-minute departure schedules.
    When asked how to get to the city centre, recommend ONLY lines going to the
    airport's own city centre / main stations (not suburban villages or other cities/countries).
    Returns stops and routes prefixed with [source-id] or NO_RELEVANT_DATA."""
    data = osm.get_transport(AIRPORT['icao'])
    if not data or (not data['stops'] and not data['routes']):
        return NO_DATA

    updated = data.get('updated')
    lines = [
        f"Local public transport near {AIRPORT['name']} "
        "(for city centre questions, recommend ONLY lines going toward the "
        "airport's own city centre / central stations, not suburban villages "
        "or other cities/countries):"
    ]
    for stop in data['stops']:
        sid = _register_source(
            _osm_id(stop['source_url']),
            f"OpenStreetMap: {stop['name']} stop (ODbL)",
            stop['source_url'],
            updated=updated,
        )
        lines.append(f"[{sid}] Public transport stop ({stop['kind']}): {stop['name']}.")

    for route in data['routes']:
        sid = _register_source(
            _osm_id(route['source_url']),
            f"OpenStreetMap: {route['type']} {route['ref'] or 'route'} (ODbL)",
            route['source_url'],
            updated=updated,
        )
        ref = route['ref'] or '?'
        net = f" ({route['network']})" if route.get('network') else ''
        route_path = f"{route['from'] or '?'} -> {route['to'] or '?'}"
        lines.append(f"[{sid}] {route['type']} line {ref}{net}: {route_path}.")

    return '\n'.join(lines)


@tool
def airport_rules(query: str) -> str:
    """Look up EU rules for air passengers (Your Europe, europa.eu): security and
    liquids in hand luggage, prohibited items, checked luggage, free assistance for
    passengers with reduced mobility, and air passenger rights.
    If the question covers multiple topics (e.g. cancelled flight AND wheelchair
    assistance), call airport_rules once per topic.
    Mention that airlines or airports may have additional rules.
    Returns passages prefixed with [source-id] or NO_RELEVANT_DATA."""
    try:
        hits = search(query, category='rule')
    except Exception:
        log.exception('airport_rules search failed for query=%r', query)
        return NO_DATA
    if not hits:
        return NO_DATA
    return '\n\n'.join(
        f"[{doc.metadata['id']}] (updated {doc.metadata['updated']}) {doc.page_content}"
        for doc, _ in hits
    )


@tool
def flight_board(board: BoardKind = 'departures', destination_or_origin: str = '') -> str:
    """Check upcoming departures or arrivals on the airport flight board (avionio.com).
    Optional `destination_or_origin` filters by city name in English, 3-letter IATA code,
    or flight/codeshare (e.g. 'Vienna' or 'VIE', NOT 'Wien').
    Note: Board statuses on small airports (e.g. KSC) may lag behind live status; always
    call flight_status before confirming live status, on-time status, or gate of a flight.
    Returns flights prefixed with [source-id] or NO_RELEVANT_DATA."""
    iata = AIRPORT.get('iata', '')
    data = avionio.get_board(iata, board)
    if not data or not data['flights']:
        return NO_DATA

    flights = data['flights']
    needle = destination_or_origin.strip().lower()
    filter_note = ''
    if needle:
        matched = [
            f for f in flights
            if needle in f['city'].lower()
            or needle == f['airport_iata'].lower()
            or needle in f['flight'].lower()
            or any(needle in cs['flight'].lower() for cs in f['codeshares'])
        ]
        if matched:
            flights = matched
        else:
            filter_note = (
                f" No exact match for '{destination_or_origin.strip()}' "
                f"(board uses English city names/IATA); showing full board:"
            )

    sid = _register_source(
        f"avionio-{iata.lower()}-{board}",
        f"Avionio {iata.upper()} {board} board (as is)",
        data['source_url'],
    )
    lines = [
        f"[{sid}] {iata.upper()} {board} (board statuses may lag behind live status; "
        f"call flight_status for live status and gate).{filter_note}"
    ]
    for f in flights[:15]:
        cs = ', '.join(c['flight'] for c in f['codeshares'])
        cs_text = f" (codeshares: {cs})" if cs else ''
        lines.append(
            f"[{sid}] {f['date']} {f['time']} | {f['flight']} ({f['airline']}) "
            f"| {f['airport_iata']} {f['city']} | board status: {f['status']}{cs_text}"
        )
    return '\n'.join(lines)


def _norm_date(text: str | None) -> str:
    """Normalize '05 Dec 2026' and '5 Dec 2026' for reliable date comparison."""
    return re.sub(r'^0', '', (text or '').strip()).lower()


@tool
def flight_status(flight: str) -> str:
    """Get live details for a specific flight number (e.g. 'W95454', 'OS 652', 'os-652')
    from avionio.com: flight date, departure & arrival cities, scheduled and estimated/actual
    times, live status, terminal, and gate. Any field shown as 'not published' must be
    reported honestly as not published. Always mention the flight date if it is not today.
    Returns flight details prefixed with [source-id] or NO_RELEVANT_DATA."""
    data = avionio.get_flight(flight)
    if not data:
        return NO_DATA

    sid = _register_source(
        f"avionio-{data['flight_slug']}",
        f"Avionio flight {data['flight']} (as is)",
        data['source_url'],
    )
    dep = data['departure']
    arr = data['arrival']

    def pub(val: str | None) -> str:
        return val if val else 'not published'

    today_str = now_local().strftime('%d %b %Y')
    date_note = ''
    if data.get('date') and _norm_date(data['date']) != _norm_date(today_str):
        date_note = (
            f"[{sid}] NOTE: This page shows the flight on {data['date']} "
            f"(today is {today_str}). Explicitly mention the date {data['date']} "
            "and do NOT reuse its live status or gate for today's flight; "
            "you may still report today's scheduled time from flight_board if available.\n"
        )

    return (
        f"{date_note}"
        f"[{sid}] Flight {data['flight']} ({pub(data['airline'])}) on {pub(data['date'])}. "
        f"Live status: {pub(data['status'])}.\n"
        f"[{sid}] Departure: {dep['airport']} {pub(dep['city'])} | "
        f"scheduled {pub(dep['scheduled_time'])} ({pub(dep['scheduled_date'])}), "
        f"{dep['status']} {pub(dep['actual_time'])} | "
        f"terminal: {pub(dep['terminal'])}, gate: {pub(dep['gate'])}, check-in: {pub(dep['checkin'])}.\n"
        f"[{sid}] Arrival: {arr['airport']} {pub(arr['city'])} | "
        f"scheduled {pub(arr['scheduled_time'])} ({pub(arr['scheduled_date'])}), "
        f"{arr['status']} {pub(arr['actual_time'])} | "
        f"terminal: {pub(arr['terminal'])}, gate: {pub(arr['gate'])}, baggage: {pub(arr['baggage'])}."
    )


def _wmo_text(code: int | None) -> str:
    """Short English label for an Open-Meteo WMO weather code."""
    if code is None:
        return 'unknown'
    if code == 0:
        return 'clear sky'
    if code in (1, 2, 3):
        return 'partly cloudy' if code < 3 else 'overcast'
    if code in (45, 48):
        return 'fog'
    if 51 <= code <= 57:
        return 'drizzle'
    if 61 <= code <= 67:
        return 'rain'
    if 71 <= code <= 77:
        return 'snow'
    if 80 <= code <= 82:
        return 'rain showers'
    if code in (85, 86):
        return 'snow showers'
    if code >= 95:
        return 'thunderstorm'
    return f'weather code {code}'


def _is_current_airport(city: str) -> bool:
    """Return True if the argument refers to the configured airport itself."""
    low = city.strip().lower()
    if not low or low in ('airport', 'here', 'local'):
        return True
    known = {
        AIRPORT.get('name', '').lower(),
        AIRPORT.get('local_name', '').lower(),
        AIRPORT.get('iata', '').lower(),
        AIRPORT.get('icao', '').lower(),
    }
    return low in known


def _geocode_city(city: str) -> tuple[float, float, str] | None:
    """Resolve an English city name to (lat, lon, 'City, Country') via Open-Meteo."""
    try:
        r = requests.get(
            OPEN_METEO_GEOCODE_URL,
            params={'name': city.strip(), 'count': 5, 'language': 'en'},
            timeout=10,
        )
        r.raise_for_status()
        results = r.json().get('results') or []
    except (requests.RequestException, ValueError):
        return None
    if not results:
        return None
    hit = max(results, key=lambda item: item.get('population') or 0)
    label = f"{hit['name']}, {hit['country']}" if hit.get('country') else hit['name']
    return hit['latitude'], hit['longitude'], label


@tool
def weather(city: str = '') -> str:
    """Get current weather and today/tomorrow forecast (2 days only) from Open-Meteo.
    Leave `city` empty for the current airport; otherwise pass the city name in English
    (e.g. 'Vienna', 'London', 'Warsaw', NOT declined/local forms like 'Wien' or 'Viedni').
    Returns weather facts prefixed with [source-id] or NO_RELEVANT_DATA."""
    if _is_current_airport(city):
        lat, lon, label = AIRPORT['lat'], AIRPORT['lon'], AIRPORT['name']
    else:
        loc = _geocode_city(city)
        if loc is None:
            return NO_DATA
        lat, lon, label = loc

    try:
        r = requests.get(
            OPEN_METEO_FORECAST_URL,
            params={
                'latitude': lat,
                'longitude': lon,
                'timezone': 'auto',
                'forecast_days': 2,
                'current': 'temperature_2m,precipitation,wind_speed_10m,weather_code',
                'daily': 'weather_code,temperature_2m_max,temperature_2m_min,precipitation_sum',
            },
            timeout=10,
        )
        r.raise_for_status()
        data = r.json()
        cur = data['current']
        daily = data['daily']
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return NO_DATA

    updated = str(cur.get('time', ''))[:10] or None
    sid = _register_source(
        'open-meteo-forecast',
        'Open-Meteo weather forecast (CC BY 4.0)',
        'https://open-meteo.com/',
        updated=updated,
    )
    lines = [
        f"[{sid}] Current weather in {label} ({cur.get('time')}): "
        f"{cur['temperature_2m']} °C, {_wmo_text(cur.get('weather_code'))}, "
        f"wind {cur['wind_speed_10m']} km/h, precipitation {cur['precipitation']} mm."
    ]
    for idx, day_label in ((0, 'Today'), (1, 'Tomorrow')):
        if idx < len(daily.get('time', [])):
            lines.append(
                f"[{sid}] {day_label} ({daily['time'][idx]}): "
                f"{_wmo_text(daily['weather_code'][idx])}, "
                f"min {daily['temperature_2m_min'][idx]} °C / max {daily['temperature_2m_max'][idx]} °C, "
                f"precipitation {daily['precipitation_sum'][idx]} mm."
            )
    return '\n'.join(lines)


TOOLS = [find_service, get_transport, airport_rules, flight_board, flight_status, weather]
