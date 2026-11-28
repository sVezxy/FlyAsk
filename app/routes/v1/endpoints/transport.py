"""Public transport from an airport to its city centre (from the database, synced from OSM)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models import Airport, TransportRoute
from app.service.transport_import import last_transport_sync

router = APIRouter(prefix="/airports", tags=["transport"])
_MODE_ORDER = {"subway": 0, "light_rail": 1, "tram": 2, "trolleybus": 3, "bus": 4}


@router.get("/{iata}/transport")
def get_transport(iata: str, db: Session = Depends(get_db)) -> dict:
    airport = db.get(Airport, iata.strip().upper())
    if airport is None:
        raise HTTPException(404, f"Аеропорт {iata.upper()} не знайдено")

    rows = db.scalars(
        select(TransportRoute).options(joinedload(TransportRoute.source))
        .where(TransportRoute.airport_iata == airport.iata)
    ).all()
    rows = sorted(rows, key=lambda r: (_MODE_ORDER.get(r.mode, 9), r.stops, r.ref or ""))
    synced = last_transport_sync(db, airport.iata)
    return {
        "airport": airport.iata,
        "city": airport.city,
        "fetched_at": synced.isoformat() if synced else None,
        "routes": [
            {
                "mode": r.mode,
                "ref": r.ref,
                "name": r.name,
                "to": r.destination,
                "operator": r.operator,
                "exit_stop": r.exit_stop,
                "exit_km": r.exit_km,
                "stops": r.stops,
                "duration": r.duration,
                "source_url": r.source.url,
            }
            for r in rows
        ],
    }
