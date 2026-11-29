"""Which airport a chat question is about.

The site opens any airport from the database (KSC, BTS, VIE, KRK...), so the chat must answer
for that airport, not for the one the server was started with (AIRPORT_ICAO in .env).
"""
from dataclasses import dataclass

from app.settings import AIRPORT


@dataclass(frozen=True)
class AirportCtx:
    iata: str      # KSC (avionio, database)
    icao: str      # LZKZ (OpenStreetMap, data/<ICAO>/ files)
    name: str
    city: str
    tz: str        # Europe/Bratislava
    country: str   # SK


def default_airport() -> AirportCtx:
    """The airport of AIRPORT_ICAO (data/<ICAO>/profile.json): used when none is given."""
    return AirportCtx(
        iata=AIRPORT['iata'], icao=AIRPORT['icao'], name=AIRPORT['name'],
        city=AIRPORT.get('city') or AIRPORT['name'], tz=AIRPORT['tz'], country=AIRPORT.get('country', ''),
    )


class UnknownAirport(Exception):
    """The requested airport is not in the database."""


def resolve_airport(iata: str | None) -> AirportCtx:
    """IATA code from the site -> airport. None/empty -> default airport.

    Raises UnknownAirport if the code is not in the database, and lets database errors
    propagate (the caller answers "temporarily unavailable" instead of guessing).
    """
    code = (iata or '').strip().upper()
    default = default_airport()
    if not code:
        return default

    from sqlalchemy.exc import SQLAlchemyError

    from app.core.database import SessionLocal
    from app.models import Airport
    from app.service.onboard import get_runtime_airport, onboard_airport

    def _from_runtime(rt: dict) -> AirportCtx:
        return AirportCtx(
            iata=rt['iata'], icao=rt['icao'], name=rt['name'], city=rt['city'],
            tz=rt['timezone'], country=rt['country_code'],
        )

    try:
        with SessionLocal() as db:
            row = db.get(Airport, code)
    except SQLAlchemyError:
        if code == default.iata:
            return default          # database down: the default airport still works from files
        rt = get_runtime_airport(code)
        if rt is not None:
            return _from_runtime(rt)
        raise
    if row is None:
        if code == default.iata:
            return default
        rt = get_runtime_airport(code)
        if rt is None and len(code) == 3 and code.isalpha():
            onboard_airport(code, sync_osm=False)
            rt = get_runtime_airport(code)
        if rt is not None:
            return _from_runtime(rt)
        raise UnknownAirport(code)
    return AirportCtx(
        iata=row.iata, icao=row.icao, name=row.name, city=row.city,
        tz=row.timezone, country=row.country_code,
    )
