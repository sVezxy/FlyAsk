"""Airport endpoints: list, live board, flight via a chosen airport."""

from datetime import datetime, timedelta, timezone
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app import avionio
from app.routes.v1.endpoints.flights import board_date, fetch_flight, is_outdated, today_in
from app.service.onboard import (
    _SITE_COUNTRY_LANG,
    get_runtime_airport,
    list_runtime_airports,
    onboard_airport,
)

router = APIRouter(prefix="/airports", tags=["airports"])

# Single source of truth for the airports the site shows. scripts/seed.py copies these
# into the database (adding ICAO + coordinates); eval/test_flights_api.py checks they match.
# lang = the country's language: the site offers it as a third option next to UK and EN.
AIRPORTS = [
    {"iata": "KSC", "city": "Košice", "name": "Міжнародний аеропорт Košice", "country": "Словаччина",
     "country_code": "SK", "lang": "sk", "timezone": "Europe/Bratislava"},
    {"iata": "BTS", "city": "Bratislava", "name": "Аеропорт M. R. Štefánik", "country": "Словаччина",
     "country_code": "SK", "lang": "sk", "timezone": "Europe/Bratislava"},
    {"iata": "VIE", "city": "Vienna", "name": "Vienna International", "country": "Австрія",
     "country_code": "AT", "lang": "de", "timezone": "Europe/Vienna"},
    {"iata": "KRK", "city": "Kraków", "name": "Kraków Airport", "country": "Польща",
     "country_code": "PL", "lang": "pl", "timezone": "Europe/Warsaw"},
]

# A "Scheduled" board row this long past its time has a stale status (small airports lag).
STALE_AFTER = timedelta(minutes=30)
_LIVE_FIELDS = ("actual_time", "actual_date", "gate", "terminal", "checkin", "baggage", "delay_min")


class OnboardRequest(BaseModel):
    query: str


def _extra_db_airports() -> list[dict]:
    """Any airports stored in PostgreSQL beyond the 4 default seeded ones."""
    try:
        from sqlalchemy import select
        from sqlalchemy.orm import joinedload

        from app.core.database import SessionLocal
        from app.models import Airport

        with SessionLocal() as db:
            rows = db.scalars(select(Airport).options(joinedload(Airport.country)).order_by(Airport.iata)).all()
            return [
                {
                    "iata": r.iata,
                    "city": r.city,
                    "name": r.name,
                    "country": r.country.name if r.country else r.country_code,
                    "country_code": r.country_code,
                    "lang": _SITE_COUNTRY_LANG.get(r.country_code),
                    "timezone": r.timezone,
                }
                for r in rows
            ]
    except Exception:
        return []


def airport_tz(iata: str) -> str | None:
    code = iata.strip().upper()
    tz = next((a["timezone"] for a in AIRPORTS if a["iata"] == code), None)
    if tz:
        return tz
    rt = get_runtime_airport(code)
    if rt:
        return rt.get("timezone")
    return next((a["timezone"] for a in _extra_db_airports() if a["iata"] == code), None)


def _norm(flight: str) -> str:
    return (flight or "").replace(" ", "").upper()


@router.get("")
def list_airports() -> list[dict]:
    result = list(AIRPORTS)
    seen = {a["iata"] for a in result}
    for extra in (*_extra_db_airports(), *list_runtime_airports()):
        if extra["iata"] not in seen:
            seen.add(extra["iata"])
            result.append(extra)
    return result


@router.post("/onboard")
def onboard(req: OnboardRequest) -> dict:
    """Automatically discover and onboard any airport by IATA, ICAO, or city name."""
    airport = onboard_airport(req.query)
    if airport is None:
        raise HTTPException(404, f"Аеропорт '{req.query.strip()}' не знайдено")
    return airport


@router.get("/{iata}/board")
def get_board(iata: str, type: Literal["departures", "arrivals"] = "departures") -> dict:
    data = avionio.get_board(iata, type)
    if data is None:
        raise HTTPException(502, f"Табло {iata.upper()} зараз недоступне")
    tz = airport_tz(iata)
    now = datetime.now(ZoneInfo(tz) if tz else timezone.utc)
    flights = []
    for f in data["flights"]:
        stale = False
        if (f.get("status") or "").strip().lower() == "scheduled":
            d = board_date(f.get("date") or "", now.date())
            try:
                hh, mm = (f.get("time") or "").split(":")
                when = datetime(d.year, d.month, d.day, int(hh), int(mm), tzinfo=now.tzinfo) if d else None
            except ValueError:
                when = None
            stale = when is not None and now - when > STALE_AFTER
        flights.append({**f, "stale": stale})
    return {**data, "flights": flights, "fetched_at": datetime.now(timezone.utc).isoformat()}


def _todays_schedule(data: dict, code: str, tz: str | None) -> dict:
    """avionio returned a past occurrence: drop its live fields, take today's time from the board."""
    side = "departure" if data["departure"]["airport"] == code else "arrival"
    other = "arrival" if side == "departure" else "departure"
    today = today_in(tz)

    entry = None
    board = avionio.get_board(code, "departures" if side == "departure" else "arrivals") or {}
    number = _norm(data["flight"])
    for f in board.get("flights", []):
        numbers = {_norm(f.get("flight"))} | {_norm(c.get("flight")) for c in f.get("codeshares", [])}
        d = board_date(f.get("date") or "", today)
        if number in numbers and d is not None and d >= today:
            entry = f
            break

    out = {**data, "outdated": True}
    for leg in (side, other):
        out[leg] = {**data[leg], **{k: None for k in _LIVE_FIELDS if k in data[leg]}, "status": "Scheduled"}
    out[other]["scheduled_date"] = None  # yesterday's date is wrong for today's flight
    if entry:
        out[side]["scheduled_time"] = entry.get("time") or out[side]["scheduled_time"]
        out[side]["scheduled_date"] = entry.get("date") or None
        out["status"] = entry.get("status") or "Scheduled"
        out["date"] = f"{entry['date']} {board_date(entry['date'], today).year}" if entry.get("date") else None
    else:
        out[side]["scheduled_date"] = None
        out["status"] = "Scheduled"
        out["date"] = None
    return out


@router.get("/{iata}/flights/{number}")
def get_airport_flight(iata: str, number: str) -> dict:
    data = fetch_flight(number)
    code = iata.strip().upper()
    if code not in (data["departure"]["airport"], data["arrival"]["airport"]):
        raise HTTPException(404, f"Рейс {data['flight']} не летить через {code}")
    tz = airport_tz(code)
    if is_outdated(data, tz):
        return _todays_schedule(data, code, tz)
    data["outdated"] = False
    return data
