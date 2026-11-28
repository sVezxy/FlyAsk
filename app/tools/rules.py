"""airport_rules: security check, liquids, prohibited items, luggage rules.

Data: data/docs/*.jsonl with category "rule" (EU sources: Your Europe, EUR-Lex).
"""
from langchain.tools import tool

from app.tools.common import NO_DATA


@tool
def airport_rules(query: str) -> str:
    """Look up airport and EU rules for passengers: security screening, liquids in hand
    luggage, prohibited items, electronics and batteries, hand and checked luggage.
    `query` is the passenger's topic, e.g. "liquids" or "power bank".
    Returns passages prefixed with source ids in [brackets], or NO_RELEVANT_DATA."""
    # TODO: same pattern as find_service, but category='rule'
    return NO_DATA
