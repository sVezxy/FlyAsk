"""HTTP API. Run:  uvicorn app.main:app --reload
Chat: http://localhost:8000   API docs: http://localhost:8000/docs
"""
import logging

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app.agent import get_source, run_agent, verified_source_ids
from app.settings import AIRPORT, FALLBACK, LANGUAGES, UNAVAILABLE, text

logging.basicConfig(level=logging.INFO, format='%(levelname)s %(name)s: %(message)s')
logging.getLogger('faiss').setLevel(logging.WARNING)
log = logging.getLogger(__name__)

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

    if not ids:
        return AskResponse(answer=text(FALLBACK, req.lang), sources=[])

    sources = [Source(id=i, **get_source(i)) for i in ids]
    return AskResponse(answer=out.answer, sources=sources)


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
