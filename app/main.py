"""HTTP API. Run:  uvicorn app.main:app --reload
Chat: http://localhost:8000   API docs: http://localhost:8000/docs
"""
import logging
import re

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.agent import TOOL_NAMES, get_source, run_agent, verified_source_ids
from app.settings import AIRPORT, CAPABILITIES, FALLBACK, LANGUAGES, UNAVAILABLE, text

logging.basicConfig(level=logging.INFO, format='%(levelname)s %(name)s: %(message)s')
logging.getLogger('faiss').setLevel(logging.WARNING)
log = logging.getLogger(__name__)

# '[osm-node-123]', '[eu-air-en-4]', '[avionio-os-652]', '[open-meteo-forecast]'
# written into the answer text, with the space before it (or after it, at the start of a line)
SOURCE_ID = r'\[(?:osm|eu|avionio|open-meteo)-[\w-]+\]'
SOURCE_TAG = re.compile(rf'(?m)^{SOURCE_ID}[ \t]*|[ \t]*{SOURCE_ID}')


def clean_answer(answer: str) -> str:
    """Remove [source-id] tags and Markdown bold: the chat UI shows plain text."""
    return SOURCE_TAG.sub('', answer).replace('**', '').strip()


app = FastAPI(title=f"FlyAsk – Ask the Airport ({AIRPORT['name']})")


class AskRequest(BaseModel):
    question: str
    lang: str = 'en'
    flight: str | None = None


class Source(BaseModel):
    id: str
    title: str
    url: str
    updated: str | None = None


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]


@app.post('/ask', response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    try:
        out, messages = run_agent(req.question, req.lang, req.flight)
    except Exception:
        log.exception('Agent failed')
        return AskResponse(answer=text(UNAVAILABLE, req.lang), sources=[])

    ids = verified_source_ids(messages, out.source_ids)
    tools_called = [call['name'] for m in messages if m.type == 'ai' for call in m.tool_calls]
    log.info('Q[%s]: %s | tools: %s | claimed: %s | verified: %s',
             req.lang, req.question, tools_called, out.source_ids, ids)

    # AgentAnswer (structured output) is not a real tool: no real tool -> greeting/off-topic
    real_tools = [name for name in tools_called if name in TOOL_NAMES]
    if not ids:
        table = FALLBACK if real_tools else CAPABILITIES
        return AskResponse(answer=text(table, req.lang), sources=[])

    sources = [Source(id=i, **get_source(i)) for i in ids]
    return AskResponse(answer=clean_answer(out.answer), sources=sources)


@app.get('/info')
def info() -> dict:
    """Basic airport metadata for the chat UI (no hardcoded airport in HTML)."""
    return {
        'icao': AIRPORT['icao'],
        'iata': AIRPORT['iata'],
        'name': AIRPORT['name'],
        'languages': LANGUAGES,
    }


@app.get('/health')
def health() -> dict:
    return {'status': 'ok'}


# Must be LAST: '/' would otherwise catch /ask, /info, and /docs.
app.mount('/', StaticFiles(directory='web', html=True), name='web')
