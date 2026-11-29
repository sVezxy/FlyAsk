"""Weather widget on the airport page: now at the airport and, with a flight, when it lands."""

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import weather
from app.core.database import get_db
from app.models import Airport
from app.routes.v1.endpoints.airports import AIRPORTS, airport_tz, get_airport_flight
from app.routes.v1.endpoints.flights import board_date, flight_date, today_in
from app.service.onboard import get_runtime_airport, onboard_airport

router = APIRouter(prefix="/airports", tags=["weather"])


def _place(db: Session, code: str, city: str | None) -> dict | None:
    """Coordinates of an airport: our database first, runtime cache, then Open-Meteo geocoding."""
    try:
        row = db.get(Airport, code)
    except SQLAlchemyError:
        row = None
    if row is not None and row.lat is not None and row.lon is not None:
        return {"iata": row.iata, "city": city or row.city, "lat": row.lat, "lon": row.lon}
    rt = get_runtime_airport(code)
    if rt is not None and rt.get("lat") is not None and rt.get("lon") is not None:
        return {"iata": rt["iata"], "city": city or rt["city"], "lat": rt["lat"], "lon": rt["lon"]}
    found = weather.geocode(city or "")
    if found is None:
        return None
    return {"iata": code, "city": city, "lat": found[0], "lon": found[1]}


def landing_time(data: dict, tz: str | None) -> datetime | None:
    """Local landing time of a flight (actual if known, else scheduled); None if unknown."""
    arr, dep = data["arrival"], data["departure"]
    hhmm = arr.get("actual_time") or arr.get("scheduled_time")
    try:
        hh, mm = (hhmm or "").split(":")
        hh, mm = int(hh), int(mm)
    except ValueError:
        return None
    day_month = arr.get("actual_date") or arr.get("scheduled_date")
    if day_month:
        day = board_date(day_month, today_in(tz))
    else:
        day = flight_date(data) or today_in(tz)
        dep_hhmm = dep.get("actual_time") or dep.get("scheduled_time") or ""
        if day and dep_hhmm and dep_hhmm > (hhmm or ""):
            day += timedelta(days=1)            # departs before midnight, lands after it
    if day is None:
        return None
    return datetime(day.year, day.month, day.day, hh, mm)


@router.get("/{iata}/weather")
def get_weather(iata: str, flight: str | None = None, db: Session = Depends(get_db)) -> dict:
    code = iata.strip().upper()
    known = next((a for a in AIRPORTS if a["iata"] == code), None)
    here = _place(db, code, known["city"] if known else None)
    if here is None and len(code) == 3 and code.isalpha():
        onboard_airport(code, db=db, sync_osm=False)
        here = _place(db, code, None)
    if here is None:
        raise HTTPException(404, f"Аеропорт {code} не знайдено")
    now = weather.now_and_next(here["lat"], here["lon"])
    if now is None:
        raise HTTPException(502, "Погода зараз недоступна")

    arrival = None
    if flight:
        try:
            data = get_airport_flight(code, flight)
        except HTTPException:
            data = None                          # unknown flight: the widget shows "now" only
        if data:
            arr = data["arrival"]
            arr_code = (arr.get("airport") or "").upper()
            at = landing_time(data, airport_tz(arr_code) or airport_tz(code))
            place = here if arr_code == code else _place(db, arr_code, arr.get("city"))
            if at and place:
                hours = weather.around(place["lat"], place["lon"], at)
                if hours is not None:
                    arrival = {
                        "flight": data["flight"], "iata": arr_code, "city": arr.get("city") or place["city"],
                        "at": at.strftime("%Y-%m-%dT%H:%M"), "here": arr_code == code, "hours": hours,
                    }

    return {
        "here": {"iata": code, "city": here["city"], **now},
        "arrival": arrival,
        "source": weather.SOURCE,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }
