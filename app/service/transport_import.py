"""OpenStreetMap -> transport_routes (lines from the airport to the city centre).

Same safety rules as osm_import:
  - Overpass down / partial answer -> nothing changes, old routes stay
  - empty answer while we already have routes -> old routes stay (likely a glitch)
  - otherwise all routes of the airport are replaced by the fresh list
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app import osm
from app.models import Airport, TransportRoute
from app.service.osm_import import _source

log = logging.getLogger(__name__)


def sync_transport(db: Session, airport: Airport, result: dict | None = None) -> dict:
    """Replace the airport's routes with a fresh OSM result. Returns counters."""
    if result is None:
        result = osm.get_city_routes(airport.icao)
    if result is None:
        log.warning("Transport sync %s: Overpass unavailable, keeping old routes", airport.iata)
        return {"airport": airport.iata, "status": "failed"}

    routes = result.get("routes") or []
    old = db.scalar(select(func.count()).select_from(TransportRoute)
                    .where(TransportRoute.airport_iata == airport.iata))
    if not routes and old:
        log.warning("Transport sync %s: empty answer, keeping %d old routes", airport.iata, old)
        return {"airport": airport.iata, "status": "empty"}

    now = datetime.now(timezone.utc)
    try:
        db.execute(delete(TransportRoute).where(TransportRoute.airport_iata == airport.iata))
        for r in routes:
            db.add(TransportRoute(
                airport_iata=airport.iata, mode=r["mode"], ref=r["ref"], name=r["name"],
                destination=r["to"], operator=r["operator"], exit_stop=r["exit_stop"],
                exit_km=r["exit_km"], stops=r["stops"], duration=r["duration"],
                osm_id=r["osm_id"], source=_source(db, r["source_url"], now),
                created_at=now, updated_at=now,
            ))
        db.commit()
    except Exception:
        db.rollback()
        raise
    log.info("Transport sync %s: %d routes (was %d)", airport.iata, len(routes), old)
    return {"airport": airport.iata, "status": "ok", "routes": len(routes), "was": old}


def last_transport_sync(db: Session, iata: str) -> datetime | None:
    ts = db.scalar(select(func.max(TransportRoute.created_at))
                   .where(TransportRoute.airport_iata == iata))
    if ts is not None and ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts
