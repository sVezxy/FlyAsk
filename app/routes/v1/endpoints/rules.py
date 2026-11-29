"""Rules that apply at an airport: EU-wide + its country + the airport itself (from the database)."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models import Airport, Rule
from app.routes.v1.endpoints.services import DB_UNAVAILABLE

router = APIRouter(prefix="/airports", tags=["rules"])


@router.get("/{iata}/rules")
def get_rules(iata: str, category: str | None = None, db: Session = Depends(get_db)) -> list[dict]:
    try:
        airport = db.get(Airport, iata.strip().upper())
        if airport is None:
            raise HTTPException(404, f"Аеропорт {iata.upper()} не знайдено")

        query = (
            select(Rule)
            .options(joinedload(Rule.source))
            .where(or_(
                Rule.scope == "eu",
                Rule.country_code == airport.country_code,
                Rule.airport_iata == airport.iata,
            ))
            .order_by(Rule.category, Rule.key)
        )
        today = date.today()
        query = query.where(
            or_(Rule.valid_from.is_(None), Rule.valid_from <= today),
            or_(Rule.valid_to.is_(None), Rule.valid_to >= today),
        )
        if category:
            query = query.where(Rule.category == category)
        rows = list(db.scalars(query))
    except SQLAlchemyError:
        raise HTTPException(503, DB_UNAVAILABLE)

    return [
        {
            "key": r.key,
            "kind": r.kind,
            "scope": r.scope,
            "category": r.category,
            "title": r.title,
            "text": r.text,
            "verdict": r.verdict,
            "source": {
                "title": r.source.title,
                "url": r.source.url,
                "checked_at": r.source.checked_at.isoformat(),
            },
        }
        for r in rows
    ]
