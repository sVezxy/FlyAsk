"""Airport endpoints: list, live board, flight via a chosen airport."""

from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, HTTPException

from app import avionio
from app.routes.v1.endpoints.flights import fetch_flight

router = APIRouter(prefix="/airports", tags=["airports"])

AIRPORTS = [
    {"iata": "KSC", "city": "Košice", "name": "Міжнародний аеропорт Košice", "country": "Словаччина", "timezone": "Europe/Bratislava"},
    {"iata": "BTS", "city": "Bratislava", "name": "Аеропорт M. R. Štefánik", "country": "Словаччина", "timezone": "Europe/Bratislava"},
    {"iata": "VIE", "city": "Vienna", "name": "Vienna International", "country": "Австрія", "timezone": "Europe/Vienna"},
    {"iata": "KRK", "city": "Kraków", "name": "Kraków Airport", "country": "Польща", "timezone": "Europe/Warsaw"},
]


@router.get("")
def list_airports() -> list[dict]:
    return AIRPORTS


@router.get("/{iata}/board")
def get_board(iata: str, type: Literal["departures", "arrivals"] = "departures") -> dict:
    data = avionio.get_board(iata, type)
    if data is None:
        raise HTTPException(502, f"Табло {iata.upper()} зараз недоступне")
    return {**data, "fetched_at": datetime.now(timezone.utc).isoformat()}


@router.get("/{iata}/flights/{number}")
def get_airport_flight(iata: str, number: str) -> dict:
    data = fetch_flight(number)
    code = iata.strip().upper()
    if code not in (data["departure"]["airport"], data["arrival"]["airport"]):
        raise HTTPException(404, f"Рейс {data['flight']} не летить через {code}")
    return data
