"""find_service: airport services and their opening hours.

Data: data/docs/*.jsonl with category "service" (OpenStreetMap -> scripts/fetch_osm.py).
"""
from langchain.tools import tool

from app.tools.common import NO_DATA


@tool
def find_service(query: str) -> str:
    """Find a service or facility at the airport and its opening hours:
    pharmacy, food and drinks, shops, ATM, currency exchange, lounges, toilets,
    family facilities, reduced-mobility assistance.
    `query` describes what the passenger needs, e.g. "pharmacy" or "somewhere to eat".
    Returns passages prefixed with source ids in [brackets], or NO_RELEVANT_DATA."""
    # TODO 1: search only services          -> kb.search(query, category='service')
    # TODO 2: nothing found                  -> return NO_DATA
    # TODO 3: return hits for the model      -> format_hits(hits)
    # LATER:  add "open now: yes/no" computed in code from opening hours + now_local()
    return NO_DATA
