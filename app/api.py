"""HTTP API. Run:  uvicorn app.api:app --reload
Frontend: http://localhost:8000   Old chat: http://localhost:8000/chat/   API docs: http://localhost:8000/docs
"""
import asyncio
import logging
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from sqlalchemy.exc import OperationalError

from app.agent import Ctx, get_agent
from app.messages import FALLBACK, UNAVAILABLE, text
from app.routes.v1.endpoints.router import api_router
from app.sources import registry
from app.verify import verified_source_ids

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


app = FastAPI(title='Ask the Airport – Košice', lifespan=lifespan)


@app.exception_handler(OperationalError)
async def db_unavailable(_, exc: OperationalError):
    """Database not running -> clear 503 for the frontend instead of a bare 500."""
    log.warning('database unavailable: %s', str(exc).splitlines()[0][:200])
    return JSONResponse(status_code=503, content={'detail': 'База даних зараз недоступна'})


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


def log_run(req: AskRequest, messages: list, claimed: list[str], verified: list[str]) -> None:
    """Debug log: which tools the agent called and which sources survived the check."""
    calls = [
        f"{c['name']}({c['args']})"
        for m in messages if m.type == 'ai'
        for c in m.tool_calls if c['name'] != 'AgentAnswer'
    ]
    log.info('Q[%s]: %s | tools: %s | claimed: %s | verified: %s',
             req.lang, req.question, calls or 'none', claimed, verified)


@app.post('/ask', response_model=AskResponse)
def ask(req: AskRequest) -> AskResponse:
    try:
        result = get_agent().invoke(
            {'messages': [{'role': 'user', 'content': req.question}]},
            context=Ctx(lang=req.lang, flight=req.flight),
        )
    except Exception:
        log.exception('Agent failed')
        return AskResponse(answer=text(UNAVAILABLE, req.lang), sources=[])

    out = result['structured_response']
    ids = verified_source_ids(result['messages'], out.source_ids)
    log_run(req, result['messages'], out.source_ids, ids)

    if not ids:  # no verified source -> no answer
        return AskResponse(answer=text(FALLBACK, req.lang), sources=[])

    known = registry()
    return AskResponse(answer=out.answer, sources=[Source(id=i, **known[i]) for i in ids])


@app.get('/health')
def health() -> dict:
    return {'status': 'ok'}


app.include_router(api_router)

# Old chat UI.
app.mount('/chat', StaticFiles(directory='web', html=True), name='web')
# Must be LAST: '/' would otherwise shadow /ask, /api and /docs.
app.mount('/', StaticFiles(directory='frontend', html=True), name='frontend')
