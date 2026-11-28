"""Source verification: the core of "trustworthy answers".

The model may claim any source id. We keep only ids that
  1) a tool really returned in THIS run, and
  2) exist in our source registry.
If nothing survives, the API replaces the answer with an honest "I don't know".
"""
import re

from app.sources import registry

SOURCE_ID = re.compile(r'\[([\w-]+)\]')


def verified_source_ids(messages: list, claimed: list[str]) -> list[str]:
    """Ids the model claimed AND tools returned AND we know. No duplicates, order kept."""
    seen = {
        sid
        for m in messages
        if m.type == 'tool'
        for sid in SOURCE_ID.findall(m.text)
    }
    known = registry()
    return list(dict.fromkeys(s for s in claimed if s in seen and s in known))
