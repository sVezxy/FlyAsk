"""Public transport from the airport to the city.

next_departures:     concrete next buses, from data/transport.json (made by scripts/parse_dpmk.py)
how_to_get_to_city:  which line, where the stop is, travel time – data/docs category "transport"
"""
from langchain.tools import tool

from app.tools.common import NO_DATA

SOURCE_ID = 'dpmk-timetable'

# Source of data/transport.json (it is not in data/docs, so we declare it here)
SOURCES = {
    SOURCE_ID: {
        'title': 'Cestovný poriadok MHD – Mesto Košice / DPMK (CC BY 4.0)',
        'url': 'https://opendata.kosice.sk/datasets/cestovn%C3%BD-poriadok-mhd',
        'updated': None,
    },
}


@tool
def next_departures(limit: int = 5) -> str:
    """Next public transport departures from the airport stop to the city, based on the
    official timetable and the current local time.
    Returns departures prefixed with a source id in [brackets], or NO_RELEVANT_DATA."""
    # TODO 1: read data/transport.json (TRANSPORT_PATH); file missing -> NO_DATA
    # TODO 2: pick today's timetable: workday / Saturday / Sunday or holiday (is_holiday)
    # TODO 3: departures after now_local(), first `limit` of them; none left today -> NO_DATA
    # TODO 4: return f'[{SOURCE_ID}] ...' + one line per departure: time, line, direction
    return NO_DATA


@tool
def how_to_get_to_city(query: str = 'city centre') -> str:
    """How to get from the airport to the city by public transport: which line,
    where the stop is, how long the ride takes, where to buy a ticket.
    Returns passages prefixed with source ids in [brackets], or NO_RELEVANT_DATA."""
    # TODO: same pattern as find_service, but category='transport'
    return NO_DATA
