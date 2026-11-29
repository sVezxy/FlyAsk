"""Services at an airport from the database (OpenStreetMap sync + manual rows)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models import Airport, Service

router = APIRouter(prefix="/airports", tags=["services"])

DB_UNAVAILABLE = "База даних недоступна"


@router.get("/{iata}/services")
def get_services(iata: str, category: str | None = None, db: Session = Depends(get_db)) -> list[dict]:
    try:
        airport = db.get(Airport, iata.strip().upper())
        if airport is None:
            raise HTTPException(404, f"Аеропорт {iata.upper()} не знайдено")
        query = (
            select(Service)
            .options(joinedload(Service.source))
            .where(Service.airport_iata == airport.iata)
            .order_by(Service.category, Service.name)
        )
        if category:
            query = query.where(Service.category == category)
        rows = list(db.scalars(query))
    except SQLAlchemyError:
        raise HTTPException(503, DB_UNAVAILABLE)

    return [
        {
            "name": s.name,
            "category": s.category,
            "subtype": s.subtype,
            "opening_hours": s.opening_hours,
            "details": s.details,
            "location": s.location,
            "source": {
                "title": s.source.title,
                "url": s.source.url,
                "checked_at": s.source.checked_at.isoformat(),
            },
        }
        for s in rows
    ]
