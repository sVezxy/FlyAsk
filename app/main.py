"""HTTP API. Run:  uvicorn app.main:app --reload
Site: http://localhost:8000   Old chat: http://localhost:8000/chat/   API docs: http://localhost:8000/docs
"""
import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.exc import OperationalError

from app.agent import get_source, run_agent, verified_source_ids
from app.airport_context import UnknownAirport, resolve_airport
from app.routes.v1.endpoints.router import api_router
from app.settings import (
    AIRPORT, FALLBACK, FALLBACK_PLAIN, LANGUAGES, UNAVAILABLE, UNAVAILABLE_PLAIN, text,
)

logging.basicConfig(level=logging.INFO, format='%(levelname)s %(name)s: %(message)s')
logging.getLogger('faiss').setLevel(logging.WARNING)
log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Start the daily OpenStreetMap -> database sync (app/service/scheduler.py)."""
    from app.core.config import settings

    task = None
    if settings.OSM_SYNC_ENABLED:
        from app.service.scheduler import osm_sync_loop
        task = asyncio.create_task(osm_sync_loop())
    yield
    if task:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title=f"FlyAsk – Ask the Airport ({AIRPORT['name']})", lifespan=lifespan)


@app.exception_handler(OperationalError)
async def db_unavailable(_, exc: OperationalError):
    """Database not running -> clear 503 for the frontend instead of a bare 500."""
    log.warning('database unavailable: %s', str(exc).splitlines()[0][:200])
    return JSONResponse(status_code=503, content={'detail': 'База даних зараз недоступна'})


class AskRequest(BaseModel):
    question: str
    lang: str = 'en'
    flight: str | None = None
    airport: str | None = None   # IATA of the airport open on the site; empty = AIRPORT_ICAO


UNKNOWN_AIRPORT = {
    'en': 'Sorry, this airport is not supported by the assistant yet.',
    'uk': 'Вибачте, цей аеропорт помічник поки не підтримує.',
    'sk': 'Prepáčte, toto letisko asistent zatiaľ nepodporuje.',
    'de': 'Entschuldigung, dieser Flughafen wird vom Assistenten noch nicht unterstützt.',
    'pl': 'Przepraszamy, asystent nie obsługuje jeszcze tego lotniska.',
}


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
        airport = resolve_airport(req.airport)
    except UnknownAirport:
        return AskResponse(answer=text(UNKNOWN_AIRPORT, req.lang), sources=[])
    except Exception:
        log.exception('Airport lookup failed')
        return AskResponse(answer=text(UNAVAILABLE_PLAIN, req.lang), sources=[])
    # fixed texts carry the phone number only for the airport it belongs to
    own = airport.iata == AIRPORT['iata']
    fallback, unavailable = (FALLBACK, UNAVAILABLE) if own else (FALLBACK_PLAIN, UNAVAILABLE_PLAIN)
    try:
        out, messages = run_agent(req.question, req.lang, req.flight, airport)
    except Exception:
        log.exception('Agent failed')
        return AskResponse(answer=text(unavailable, req.lang), sources=[])

    ids = verified_source_ids(messages, out.source_ids)
    tools_called = [call['name'] for m in messages if m.type == 'ai' for call in m.tool_calls]
    log.info('Q[%s/%s]: %s | tools: %s | claimed: %s | verified: %s',
             airport.iata, req.lang, req.question, tools_called, out.source_ids, ids)

    if not ids:
        return AskResponse(answer=text(fallback, req.lang), sources=[])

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


app.include_router(api_router)  # /api/v1: airports, board, flights, rules

# Old chat UI.
app.mount('/chat', StaticFiles(directory='web', html=True), name='web')
# Must be LAST: '/' would otherwise catch /ask, /info, /api and /docs.
app.mount('/', StaticFiles(directory='frontend', html=True), name='frontend')
