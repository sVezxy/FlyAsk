"""Places at an airport (cafes, ATMs, car rental...) from the database (OSM sync + manual rows)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models import Airport, Service
from app.models.service import SERVICE_CATEGORIES
from app.service.osm_import import last_sync

router = APIRouter(prefix="/airports", tags=["services"])


@router.get("/{iata}/services")
def get_services(iata: str, category: str | None = None, db: Session = Depends(get_db)) -> dict:
    airport = db.get(Airport, iata.strip().upper())
    if airport is None:
        raise HTTPException(404, f"Аеропорт {iata.upper()} не знайдено")
    if category and category not in SERVICE_CATEGORIES:
        raise HTTPException(422, f"Невідома категорія {category}")

    query = (
        select(Service)
        .options(joinedload(Service.source))
        .where(Service.airport_iata == airport.iata)
        .order_by(Service.category, Service.opening_hours.is_(None), Service.name)
    )
    if category:
        query = query.where(Service.category == category)

    synced = last_sync(db, airport.iata)
    return {
        "airport": airport.iata,
        "fetched_at": synced.isoformat() if synced else None,
        "items": [
            {
                "category": s.category,
                "subtype": s.subtype,
                "name": s.name,
                "location": s.location,
                "opening_hours": s.opening_hours,
                "details": s.details,
                "source_url": s.source.url,
            }
            for s in db.scalars(query)
        ],
    }
