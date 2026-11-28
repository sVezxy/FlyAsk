"""airport_info: general information about the airport.

Data: data/docs/*.jsonl with category "airport" (terminal, address, opening, Wi-Fi, left luggage).
"""
from langchain.tools import tool

from app.tools.common import NO_DATA


@tool
def airport_info(query: str) -> str:
    """General information about the airport: name and codes, address, terminal,
    when the building is open, Wi-Fi, left luggage, contacts and information desk.
    `query` is the passenger's topic, e.g. "wifi" or "is the airport open at night".
    Returns passages prefixed with source ids in [brackets], or NO_RELEVANT_DATA."""
    # TODO: same pattern as find_service, but category='airport'
    return NO_DATA
