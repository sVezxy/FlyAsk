"""Agent tools: one file per core requirement.

Contract for EVERY tool:
  1. a function decorated with @tool, typed arguments, a clear docstring (the model reads it
     to decide when to call the tool)
  2. returns a string where every fact starts with a [source-id] -> use format_hits()
  3. returns NO_DATA when it has nothing reliable (never guesses)
  4. never raises: catch network / file errors and return NO_DATA
  5. source ids that do not come from data/docs are declared in a SOURCES dict in its file

Core requirement            -> tool                     -> file
services + opening hours    -> find_service             -> services.py
airport rules               -> airport_rules            -> rules.py
general airport info        -> airport_info             -> airport_info.py
public transport to city    -> next_departures,         -> transport.py
                               how_to_get_to_city
(language, sources, "I don't know" are handled by agent.py / verify.py, not by tools)
"""
from app.tools import airport_info, rules, services, transport

# Tools the agent can use.
TOOLS = [
    services.find_service,
    rules.airport_rules,
    airport_info.airport_info,
    transport.next_departures,
    transport.how_to_get_to_city,
]

# Source ids returned by tools that do not come from data/docs -> {title, url, updated}
TOOL_SOURCES = {
    **transport.SOURCES,
}
