"""Check the local API before writing anything else.

Usage:  python scripts/smoke_test.py                 (model from .env)
        python scripts/smoke_test.py glm-5.3-flash   (try another model)
"""
import sys

from langchain.tools import tool

sys.path.insert(0, '.')
import app.agent  # noqa: E402
from app.knowledge import get_embeddings  # noqa: E402

if len(sys.argv) > 1:
    app.agent.LLM_MODEL = sys.argv[1]
print('Model:', app.agent.LLM_MODEL)


@tool
def get_gate(flight: str) -> str:
    """Return the departure gate for a flight number."""
    return f'Flight {flight} departs from gate 3.'


model = app.agent.get_model()

print('\n1) Chat (Slovak):')
print('  ', model.invoke('Povedz jednou vetou po slovensky: kde je lekáreň?').text)

print('\n2) Tool calling:')
msg = model.bind_tools([get_gate]).invoke('From which gate does flight W6 1234 depart?')
print('   tool_calls =', msg.tool_calls)
print('   OK' if msg.tool_calls else '   !!! model did NOT call the tool')

print('\n3) Embeddings:')
vec = get_embeddings().embed_query('Where is the pharmacy?')
print(f'   {len(vec)} dims, first values {vec[:3]}')
