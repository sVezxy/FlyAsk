"""Seed countries and airports — only the ones the site already shows.

Source of truth for names/cities/timezones: AIRPORTS in app/routes/v1/endpoints/airports.py
(the API serves that list; this script only mirrors it into the database).
Here we only add technical fields (ICAO for OpenStreetMap, coordinates).
Safe to run many times (upsert by primary key).

Usage:  python -m scripts.seed
"""
import sys

sys.path.insert(0, ".")

from app.core.database import SessionLocal  # noqa: E402
from app.models import Airport, Country  # noqa: E402
from app.routes.v1.endpoints.airports import AIRPORTS  # noqa: E402

# Country names exactly as AIRPORTS uses them on the site.
COUNTRIES = {
    "Словаччина": {"code": "SK", "in_eu": True, "in_schengen": True, "currency": "EUR"},
    "Австрія": {"code": "AT", "in_eu": True, "in_schengen": True, "currency": "EUR"},
    "Польща": {"code": "PL", "in_eu": True, "in_schengen": True, "currency": "PLN"},
}

# Technical fields per airport: ICAO (used by app/osm.py) and coordinates.
EXTRA = {
    "KSC": {"icao": "LZKZ", "lat": 48.6631, "lon": 21.2411},
    "BTS": {"icao": "LZIB", "lat": 48.1702, "lon": 17.2127},
    "VIE": {"icao": "LOWW", "lat": 48.1103, "lon": 16.5697},
    "KRK": {"icao": "EPKK", "lat": 50.0777, "lon": 19.7848},
}


def main() -> None:
    with SessionLocal() as db:
        for name, c in COUNTRIES.items():
            db.merge(Country(name=name, **c))
        for a in AIRPORTS:
            db.merge(Airport(
                iata=a["iata"],
                name=a["name"],
                city=a["city"],
                country_code=COUNTRIES[a["country"]]["code"],
                timezone=a["timezone"],
                **EXTRA[a["iata"]],
            ))
        db.commit()
    print(f"seed: {len(COUNTRIES)} countries, {len(AIRPORTS)} airports")


if __name__ == "__main__":
    main()
