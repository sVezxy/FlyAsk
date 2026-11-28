"""Background OSM sync: started by the FastAPI lifespan in app/main.py.

Every hour it checks which airports were synced more than OSM_SYNC_HOURS ago (or never)
and re-imports only those (services, then transport routes to the city centre). Errors are logged; the server keeps running.
"""
import asyncio
import logging

from sqlalchemy import select

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import Airport
from app.service.osm_import import is_due, sync_airport
from app.service.transport_import import sync_transport

log = logging.getLogger(__name__)
CHECK_EVERY_SECONDS = 3600


def sync_due_airports(force: bool = False, only: list[str] | None = None) -> list[dict]:
    """Sync airports whose OSM data is older than OSM_SYNC_HOURS (all of them if force)."""
    results = []
    with SessionLocal() as db:
        query = select(Airport).order_by(Airport.iata)
        if only:
            query = query.where(Airport.iata.in_([c.upper() for c in only]))
        for airport in db.scalars(query).all():
            if not force and not is_due(db, airport.iata, settings.OSM_SYNC_HOURS):
                continue
            try:
                results.append(sync_airport(db, airport))
            except Exception:
                log.exception("OSM sync %s failed", airport.iata)
                results.append({"airport": airport.iata, "status": "error"})
            try:  # separate, so a transport problem never blocks the services sync
                results.append({**sync_transport(db, airport), "kind": "transport"})
            except Exception:
                log.exception("Transport sync %s failed", airport.iata)
                results.append({"airport": airport.iata, "status": "error", "kind": "transport"})
    return results


async def osm_sync_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(sync_due_airports)
        except Exception:  # e.g. database not running
            log.exception("OSM sync check failed, retry in %ds", CHECK_EVERY_SECONDS)
        await asyncio.sleep(CHECK_EVERY_SECONDS)
