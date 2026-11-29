"""Agent tools, built per airport: make_tools(airport) -> the 5 tools for that airport.

Data: services, transport routes and rules come from the database (the same rows the site's
tabs show), flights from app/avionio.py. If the database is down, services and transport fall
back to the local OpenStreetMap files (only for airports that have them).

Every tool returns facts prefixed with [source-id] or NO_RELEVANT_DATA, and never
raises exceptions. Dynamic tool sources are registered in TOOL_SOURCES so
app/agent.py can verify every source id the model cites.
"""
import logging
import re
from datetime import datetime
from typing import Literal
from zoneinfo import ZoneInfo

from langchain.tools import tool

from app import avionio, osm
from app import weather as wx
from app.airport_context import AirportCtx, default_airport
from app.knowledge import search

log = logging.getLogger(__name__)

NO_DATA = 'NO_RELEVANT_DATA'

# Dynamic sources added by tools at runtime: source_id -> {title, url, updated}
TOOL_SOURCES: dict[str, dict] = {}

# Only categories with data somewhere: an empty one (info desk, luggage storage...) lures the
# model away from airport_rules for questions like "my bag did not arrive, where do I go?".
ServiceCategory = Literal['food_and_drinks', 'shops', 'cash', 'parking_and_cars', 'pharmacy']
BoardKind = Literal['departures', 'arrivals']


def now_local(airport: AirportCtx | None = None) -> datetime:
    """Current local time at the airport."""
    return datetime.now(ZoneInfo((airport or default_airport()).tz))


def _register_source(source_id: str, title: str, url: str, updated: str | None = None) -> str:
    """Register a verifiable source URL in TOOL_SOURCES and return its id."""
    TOOL_SOURCES[source_id] = {'title': title, 'url': url, 'updated': updated}
    return source_id


def _osm_id(source_url: str) -> str:
    """Turn 'https://www.openstreetmap.org/node/123' into 'osm-node-123'."""
    parts = source_url.rstrip('/').split('/')
    return f'osm-{parts[-2]}-{parts[-1]}'


def _iso(value) -> str | None:
    """date or datetime -> 'YYYY-MM-DD'."""
    return value.isoformat()[:10] if value else None


def _db():
    """A database session (imported lazily: offline tests never need a database)."""
    from app.core.database import SessionLocal
    return SessionLocal()


# ---------------------------------------------------------------- data access

def _services_from_db(airport: AirportCtx, category: str) -> list[dict] | None:
    """Rows of one category at the airport; None if the database is unavailable."""
    from sqlalchemy import select
    from sqlalchemy.orm import joinedload

    from app.models import Service
    try:
        with _db() as db:
            rows = db.scalars(
                select(Service).options(joinedload(Service.source))
                .where(Service.airport_iata == airport.iata, Service.category == category)
                .order_by(Service.opening_hours.is_(None), Service.name)
            ).all()
            return [{
                'name': s.name, 'subtype': s.subtype or category, 'location': s.location,
                'opening_hours': s.opening_hours, 'details': s.details, 'phone': s.phone,
                'osm': f'osm-{s.osm_type}-{s.osm_id}' if s.osm_type and s.osm_id else None,
                'manual_id': f'svc-{s.id}', 'source_title': s.source.title, 'source_url': s.source.url,
                'checked': _iso(s.source.checked_at),
            } for s in rows]
    except Exception:
        log.warning('services: database unavailable', exc_info=True)
        return None


def _routes_from_db(airport: AirportCtx) -> list[dict] | None:
    """Public transport lines airport -> city centre; None if the database is unavailable."""
    from sqlalchemy import select
    from sqlalchemy.orm import joinedload

    from app.models import TransportRoute
    try:
        with _db() as db:
            rows = db.scalars(
                select(TransportRoute).options(joinedload(TransportRoute.source))
                .where(TransportRoute.airport_iata == airport.iata)
                .order_by(TransportRoute.stops)
            ).all()
            return [{
                'mode': r.mode, 'ref': r.ref, 'to': r.destination, 'operator': r.operator,
                'exit_stop': r.exit_stop, 'exit_km': r.exit_km, 'stops': r.stops,
                'duration': r.duration, 'osm_id': r.osm_id,
                'checked': _iso(r.source.checked_at),
            } for r in rows]
    except Exception:
        log.warning('transport: database unavailable', exc_info=True)
        return None


def _rules_for(airport: AirportCtx) -> tuple[dict, dict] | None:
    """(rules that apply at the airport by key, {key: category} of rules for OTHER countries/airports).

    None if the database is unavailable.
    """
    from sqlalchemy import select
    from sqlalchemy.orm import joinedload

    from app.models import Rule
    try:
        with _db() as db:
            rows = db.scalars(select(Rule).options(joinedload(Rule.source))).all()
            applies, foreign = {}, {}
            for r in rows:
                ok = (r.scope == 'eu' or (r.scope == 'country' and r.country_code == airport.country)
                      or (r.scope == 'airport' and r.airport_iata == airport.iata))
                if ok:
                    applies[r.key] = {
                        'key': r.key, 'scope': r.scope, 'category': r.category,
                        'title': r.title, 'text': r.text, 'source_title': r.source.title,
                        'source_url': r.source.url,
                        'updated': _iso(r.source.checked_at),
                    }
                else:
                    foreign[r.key] = r.category
            return applies, foreign
    except Exception:
        log.warning('rules: database unavailable', exc_info=True)
        return None


# ---------------------------------------------------------------- tools

def make_tools(airport: AirportCtx) -> list:
    """The agent's tools for one airport (same names for every airport)."""

    @tool
    def find_service(category: ServiceCategory) -> str:
        """Find services inside the airport: food_and_drinks (cafes, restaurants, bars),
        shops, cash (ATM, bank, currency exchange), parking_and_cars (parking, car rental,
        taxi), or pharmacy. Not for lost or delayed luggage: use airport_rules.
        If opening hours say 'not published', do not invent them.
        Returns places prefixed with [source-id] or NO_RELEVANT_DATA (= the airport has none on record)."""
        items = _services_from_db(airport, category)
        if items is None:                       # database down: local OSM file, if any
            return _services_from_osm_file(airport, category)
        if not items:
            return NO_DATA

        lines = []
        for item in items[:15]:
            if item['osm']:
                sid = _register_source(item['osm'], f"OpenStreetMap: {item['name']} (ODbL)",
                                       item['source_url'], item['checked'])
            else:
                sid = _register_source(item['manual_id'], f"{item['source_title']}: {item['name']}",
                                       item['source_url'], item['checked'])
            hours = item['opening_hours'] or 'not published'
            line = f"[{sid}] {item['name']} ({item['subtype']}). Opening hours: {hours}."
            if item['location']:
                line += f" Location: {item['location']}."
            extra = '; '.join(x for x in (item['details'], item['phone']) if x)
            if extra:
                line += f" Details: {extra}."
            lines.append(line)
        return '\n'.join(lines)

    @tool
    def get_transport() -> str:
        """Public transport from the airport to the city centre (bus, trolleybus, tram, metro;
        no trains): line number, direction, the stop to get off at near the centre and how many
        stops it is. Does not contain minute-by-minute timetables.
        Returns lines prefixed with [source-id] or NO_RELEVANT_DATA."""
        routes = _routes_from_db(airport)
        if routes is None:
            return _transport_from_osm_file(airport)
        if not routes:
            return NO_DATA

        lines = []
        for r in routes[:10]:
            url = f'https://www.openstreetmap.org/relation/{r["osm_id"]}'
            sid = _register_source(f'osm-relation-{r["osm_id"]}',
                                   f"OpenStreetMap: {r['mode']} {r['ref'] or ''} (ODbL)".replace('  ', ' '),
                                   url, r['checked'])
            line = f"[{sid}] {r['mode']} line {r['ref'] or '?'} towards {r['to'] or '?'}"
            if r['operator']:
                line += f" ({r['operator']})"
            line += (f": from the airport stop, get off at {r['exit_stop'] or 'the stop nearest the centre'}"
                     f" after {r['stops']} stops, {r['exit_km']} km from the centre of {airport.city}.")
            if r['duration']:
                line += f" Travel time: {r['duration']}."
            lines.append(line)
        return '\n'.join(lines)

    @tool
    def airport_rules(query: str) -> str:
        """Look up EU and national rules for air passengers (Your Europe, europa.eu): security
        and liquids in hand luggage, prohibited items, checked luggage, cash, alcohol, food and
        pets when travelling, free assistance for passengers with reduced mobility, and air
        passenger rights (delay, cancellation, lost baggage), and this airport's own information
        such as where to report lost, delayed or damaged luggage and its lost-and-found contacts.
        Mention that airlines or airports may have additional rules.
        Returns passages prefixed with [source-id] or NO_RELEVANT_DATA."""
        try:
            hits = search(query, category='rule')
        except Exception:
            return NO_DATA
        if not hits:
            return NO_DATA

        # The search index holds one airport's documents. EU rules are the same everywhere;
        # a country rule of another country (e.g. Slovak pet rules at Kraków) is swapped for
        # this airport's own rule of that category, or dropped.
        rules = _rules_for(airport)
        out, seen = [], set()
        for doc, _ in hits:
            doc_id = doc.metadata['id']
            if rules is None:
                if airport != default_airport() and not doc_id.startswith('eu-'):
                    continue                      # no database: keep only EU-wide passages
                out.append(f"[{doc_id}] (updated {doc.metadata['updated']}) {doc.page_content}")
                continue
            applies, foreign = rules
            if doc_id not in foreign:
                if doc_id not in seen:
                    seen.add(doc_id)
                    out.append(f"[{doc_id}] (updated {doc.metadata['updated']}) {doc.page_content}")
                continue
            category = foreign[doc_id]
            for r in applies.values():
                if r['scope'] != 'eu' and r['category'] == category and r['key'] not in seen:
                    seen.add(r['key'])
                    sid = _register_source(r['key'], r['source_title'], r['source_url'], r['updated'])
                    out.append(f"[{sid}] (updated {r['updated']}) {r['title']}. {r['text']}")

        # This airport's own rules (e.g. where its lost-luggage office is) for the same topics
        # as the passages found, or whose title shares a word with the question. They go first.
        if rules is not None:
            applies, _ = rules
            topics = {applies[i]['category'] for i in seen if i in applies}
            words = {w for w in re.findall(r'\w{4,}', query.lower())}
            own = [r for r in applies.values() if r['scope'] == 'airport' and r['key'] not in seen
                   and (r['category'] in topics or words & set(re.findall(r'\w{4,}', r['title'].lower())))]
            for r in reversed(own):
                sid = _register_source(r['key'], r['source_title'], r['source_url'], r['updated'])
                out.insert(0, f"[{sid}] (updated {r['updated']}) {r['title']}. {r['text']}")
        return '\n\n'.join(out) if out else NO_DATA

    @tool
    def flight_board(board: BoardKind = 'departures', destination_or_origin: str = '') -> str:
        """Check upcoming departures or arrivals on the airport flight board (avionio.com).
        Optional `destination_or_origin` filters by city, airport IATA, or flight/codeshare
        (e.g. 'London', 'VIE', 'W95454'). For live status, arrival time, terminal, and gate
        of a specific flight, also call flight_status.
        Returns flights prefixed with [source-id] or NO_RELEVANT_DATA."""
        iata = airport.iata
        data = avionio.get_board(iata, board)
        if not data or not data['flights']:
            return NO_DATA

        flights = data['flights']
        needle = destination_or_origin.strip().lower()
        if needle:
            flights = [
                f for f in flights
                if needle in f['city'].lower()
                or needle == f['airport_iata'].lower()
                or needle in f['flight'].lower()
                or any(needle in cs['flight'].lower() for cs in f['codeshares'])
            ]
            if not flights:
                return NO_DATA

        sid = _register_source(
            f"avionio-{iata.lower()}-{board}",
            f"Avionio {iata.upper()} {board} board (as is)",
            data['source_url'],
        )
        lines = [
            f"[{sid}] {iata.upper()} {board} (note: call flight_status for live status and gate):"
        ]
        for f in flights[:15]:
            cs = ', '.join(c['flight'] for c in f['codeshares'])
            cs_text = f" (codeshares: {cs})" if cs else ''
            lines.append(
                f"[{sid}] {f['date']} {f['time']} | {f['flight']} ({f['airline']}) "
                f"| {f['airport_iata']} {f['city']} | board status: {f['status']}{cs_text}"
            )
        return '\n'.join(lines)

    @tool
    def weather(place: str = '', date: str = '', time: str = '') -> str:
        """Weather forecast (Open-Meteo), now or at a given local time up to 16 days ahead.
        `place`: leave empty for this airport; otherwise a city name in English
        (e.g. 'Vienna', 'London', 'Malaga', NOT local or declined forms like 'Wien' or 'Відні').
        `date` (YYYY-MM-DD or '29 Nov') and `time` (HH:MM, local time of the place): when the
        passenger needs it; leave both empty for now and the next hours.
        For "weather when I land / arrive", first call flight_status for the passenger's flight,
        then pass its arrival city, arrival date, and arrival time here.
        Returns weather facts prefixed with [source-id] or NO_RELEVANT_DATA."""
        return _weather(airport, place, date, time)

    return [find_service, get_transport, airport_rules, flight_board, flight_status, weather]


# ---------------------------------------------------------------- weather (same data as the page widget)
WEATHER_WORDS = {
    'clear': 'clear sky', 'partly': 'partly cloudy', 'cloudy': 'overcast', 'fog': 'fog',
    'drizzle': 'drizzle', 'rain': 'rain', 'showers': 'rain showers', 'snow': 'snow',
    'thunder': 'thunderstorm', 'unknown': 'unknown',
}


def _airport_coords(iata: str) -> tuple[float, float] | None:
    """Coordinates of an airport from the database or runtime onboard cache."""
    code = iata.upper()
    try:
        from app.models import Airport
        with _db() as db:
            row = db.get(Airport, code)
        if row is not None and row.lat is not None and row.lon is not None:
            return (row.lat, row.lon)
    except Exception:  # noqa: BLE001 - no database: fall back to runtime cache / geocoding
        pass
    from app.service.onboard import get_runtime_airport
    rt = get_runtime_airport(code)
    return (rt['lat'], rt['lon']) if rt is not None and rt.get('lat') is not None else None


def _weather_place(airport: AirportCtx, place: str) -> tuple[float, float, str] | None:
    """`place` ('' = this airport, a city or an IATA code) -> (lat, lon, label)."""
    low = place.strip().lower()
    mine = {'', 'airport', 'here', airport.iata.lower(), airport.icao.lower(),
            airport.city.lower(), airport.name.lower()}
    if low in mine:
        found = _airport_coords(airport.iata) or wx.geocode(airport.city)
        return (*found, f'{airport.name} ({airport.city})') if found else None
    if len(low) == 3 and low.isalpha():
        found = _airport_coords(low)
        if found:
            return (*found, low.upper())
    found = wx.geocode(place)
    return (*found, place.strip()) if found else None


def _weather_when(date: str, time: str) -> datetime | None:
    """'2026-11-29' / '29 Nov' / '29 Nov 2026' + 'HH:MM' -> naive local datetime."""
    today = datetime.now().date()
    day = None
    for fmt in ('%Y-%m-%d', '%d %b %Y', '%d %B %Y'):
        try:
            day = datetime.strptime(date.strip(), fmt).date()
            break
        except ValueError:
            pass
    if day is None and date.strip():
        try:
            day = datetime.strptime(f'{date.strip()} {today.year}', '%d %b %Y').date()
        except ValueError:
            return None
        if (today - day).days > 180:          # '3 Jan' asked in December
            day = day.replace(year=day.year + 1)
    try:
        hh, mm = (time.strip() or '12:00').split(':')[:2]
        return datetime.combine(day or today, datetime.min.time()).replace(hour=int(hh), minute=int(mm))
    except ValueError:
        return None


def _hour_line(h: dict) -> str:
    rain = f", precipitation {h['precip']} mm" if h['precip'] else ''
    chance = f" ({h['prob']}% chance)" if h.get('prob') else ''
    return (f"{h['time'][11:16]} {h['temp']} °C, {WEATHER_WORDS.get(h['kind'], h['kind'])}"
            f"{rain}{chance}, wind {h['wind']} km/h")


def _weather(airport: AirportCtx, place: str, date: str, time: str) -> str:
    where = _weather_place(airport, place)
    if where is None:
        return NO_DATA
    lat, lon, label = where
    sid = _register_source('open-meteo-forecast', 'Open-Meteo weather forecast (CC BY 4.0)',
                           wx.SOURCE['url'], updated=datetime.now().date().isoformat())

    if not date.strip() and not time.strip():
        now = wx.now_and_next(lat, lon)
        if now is None:
            return NO_DATA
        cur = now['current']
        lines = [f"[{sid}] Weather in {label} now ({cur['time'].replace('T', ' ')} local time): "
                 f"{cur['temp']} °C, {WEATHER_WORDS.get(cur['kind'], cur['kind'])}, "
                 f"wind {cur['wind']} km/h, precipitation {cur['precip']} mm."]
        lines += [f"[{sid}] {_hour_line(h)}." for h in now['hours']]
        return '\n'.join(lines)

    at = _weather_when(date, time)
    if at is None:
        return NO_DATA
    hours = wx.around(lat, lon, at)
    if hours is None:
        return NO_DATA
    if not hours:
        return f'{NO_DATA}: Open-Meteo forecasts only {wx.MAX_DAYS} days ahead; {at:%Y-%m-%d} is too far.'
    lines = [f"[{sid}] Forecast for {label} on {at:%Y-%m-%d} around {at:%H:%M} (local time there), by hour:"]
    lines += [f"[{sid}] {_hour_line(h)}." for h in hours]
    return '\n'.join(lines)


def _services_from_osm_file(airport: AirportCtx, category: str) -> str:
    """Fallback without a database: data/<ICAO>/osm.json, never fetched live here."""
    if category not in osm.CATEGORIES:
        return NO_DATA
    data = osm.get_services(airport.icao, category, fetch_if_missing=False)
    if not data or not data['items']:
        return NO_DATA
    lines = []
    for item in data['items']:
        sid = _register_source(_osm_id(item['source_url']), f"OpenStreetMap: {item['name']} (ODbL)",
                               item['source_url'])
        hours = item['opening_hours'] or 'not published'
        line = f"[{sid}] {item['name']} ({item['subtype']}). Opening hours: {hours}."
        if item['details']:
            line += f" Details: {item['details']}."
        lines.append(line)
    return '\n'.join(lines)


def _transport_from_osm_file(airport: AirportCtx) -> str:
    """Fallback without a database: lines stopping near the terminal (direction not checked)."""
    data = osm.get_transport(airport.icao, fetch_if_missing=False)
    if not data or not data['routes']:
        return NO_DATA
    lines = []
    for route in data['routes']:
        sid = _register_source(_osm_id(route['source_url']),
                               f"OpenStreetMap: {route['type']} {route['ref'] or 'route'} (ODbL)",
                               route['source_url'])
        lines.append(f"[{sid}] {route['type']} line {route['ref'] or '?'}: "
                     f"{route['from'] or '?'} -> {route['to'] or '?'} "
                     "(stops near the terminal; whether it reaches the centre is not checked).")
    return '\n'.join(lines)


@tool
def flight_status(flight: str) -> str:
    """Get live details for a specific flight number (e.g. 'W95454', 'OS 652', 'os-652')
    from avionio.com: departure & arrival cities, scheduled and estimated/actual times,
    live status, terminal, and gate. Any field shown as 'not published' must be reported
    honestly as not published.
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

    return (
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


# Tools of the default airport (AIRPORT_ICAO): the old chat, eval scripts and offline tests.
TOOLS = make_tools(default_airport())
find_service, get_transport, airport_rules, flight_board = TOOLS[:4]
TOOL_NAMES = [t.name for t in TOOLS]
