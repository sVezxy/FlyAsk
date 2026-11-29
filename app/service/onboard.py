"""Automatic on-demand onboarding of any airport from open data (OSM + Open-Meteo).

Given a 3-letter IATA code (e.g. 'PRG', 'DXB'), 4-letter ICAO code ('LKPR'), or city name
('Prague', 'Dubai'), discovers the airport via Overpass + Nominatim + Open-Meteo, saves it
into PostgreSQL (when available) + runtime cache, and triggers OSM services & city-route sync.
"""
import logging
import re

import requests
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import osm, weather

log = logging.getLogger(__name__)

USER_AGENT = "AskTheAirport/0.1 (hackathon passenger assistant)"
NOMINATIM_REVERSE = "https://nominatim.openstreetmap.org/reverse"
OPEN_METEO_TZ = "https://api.open-meteo.com/v1/forecast"

_EU_CODES = {
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR", "HU",
    "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO", "SK", "SI", "ES", "SE",
}
_SCHENGEN_CODES = (_EU_CODES - {"CY", "IE"}) | {"CH", "IS", "LI", "NO"}
# Languages supported as the third site UI button (frontend/js/i18n.js)
_SITE_COUNTRY_LANG = {"SK": "sk", "AT": "de", "DE": "de", "CH": "de", "LI": "de", "PL": "pl"}
_CURRENCIES = {
    "AT": "EUR", "BE": "EUR", "HR": "EUR", "CY": "EUR", "EE": "EUR", "FI": "EUR",
    "FR": "EUR", "DE": "EUR", "GR": "EUR", "IE": "EUR", "IT": "EUR", "LV": "EUR",
    "LT": "EUR", "LU": "EUR", "MT": "EUR", "NL": "EUR", "PT": "EUR", "SK": "EUR",
    "SI": "EUR", "ES": "EUR", "PL": "PLN", "CZ": "CZK", "HU": "HUF", "GB": "GBP",
    "CH": "CHF", "NO": "NOK", "SE": "SEK", "DK": "DKK", "RO": "RON", "BG": "BGN",
    "AE": "AED", "US": "USD", "TR": "TRY", "UA": "UAH", "JP": "JPY", "CA": "CAD",
}

# In-memory cache of onboarded airports (also serves as fallback when PostgreSQL is offline)
_RUNTIME_AIRPORTS: dict[str, dict] = {}


def clear_runtime_airports() -> None:
    """Clear in-memory onboarded airports (for tests)."""
    _RUNTIME_AIRPORTS.clear()


def get_runtime_airport(iata: str) -> dict | None:
    """Return a runtime-onboarded airport dict by 3-letter IATA code, or None."""
    return _RUNTIME_AIRPORTS.get((iata or "").strip().upper())


def list_runtime_airports() -> list[dict]:
    """Return all runtime-onboarded airports in API format."""
    return [_to_api_dict(a) for a in _RUNTIME_AIRPORTS.values()]


def _to_api_dict(a: dict) -> dict:
    """Return the exact dict shape expected by GET /api/v1/airports."""
    return {
        "iata": a["iata"],
        "city": a["city"],
        "name": a["name"],
        "country": a.get("country") or a.get("country_code", ""),
        "country_code": a["country_code"],
        "lang": a.get("lang"),
        "timezone": a["timezone"],
    }


def _overpass(query: str) -> list[dict]:
    for endpoint in osm.OVERPASS_URLS:
        try:
            r = requests.post(
                endpoint,
                data={"data": query},
                headers={"User-Agent": USER_AGENT},
                timeout=15,
            )
            if r.status_code == 200:
                body = r.json()
                if isinstance(body, dict) and isinstance(body.get("elements"), list):
                    return body["elements"]
        except (requests.RequestException, ValueError):
            continue
    return []


def _pick_aerodrome(elements: list[dict]) -> dict | None:
    """Pick the best commercial airport element (preferring IATA + ICAO + international/polygon)."""
    candidates = []
    for el in elements:
        tags = el.get("tags") or {}
        iata = (tags.get("iata") or "").strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", iata):
            continue
        center = el.get("center") or el
        if "lat" not in center or "lon" not in center:
            continue
        icao = (tags.get("icao") or "").strip().upper()
        title = (tags.get("aerodrome:type") or tags.get("name:en") or tags.get("name") or "").lower()
        score = (
            1 if re.fullmatch(r"[A-Z]{4}", icao) else 0,
            1 if "international" in title else 0,
            1 if el.get("type") in ("way", "relation") else 0,
            1 if tags.get("wikidata") else 0,
        )
        candidates.append((score, el))
    if not candidates:
        return None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1]


def _city_from_name(name: str) -> str | None:
    """Extract 'Munich' from 'Munich International Airport' when reverse geocoding returns a suburb."""
    m = re.match(r"^([A-Za-zÀ-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ\s-]{1,30}?)\s+(?:International\s+)?Airport\b", name)
    if not m:
        return None
    candidate = m.group(1).strip()
    if any(w in candidate.lower() for w in ("international", "regional", "national", "john paul", "václav")):
        return None
    return candidate


def discover_airport(query: str) -> dict | None:
    """Discover an airport from OpenStreetMap + Open-Meteo + Nominatim by IATA, ICAO, or city."""
    raw = (query or "").strip()
    if not raw or len(raw) > 60:
        return None

    hint_city = None
    if re.fullmatch(r"[A-Za-z]{3}", raw):
        q = f'[out:json][timeout:15];nwr["aeroway"="aerodrome"]["iata"="{raw.upper()}"];out tags center;'
        els = _overpass(q)
    elif re.fullmatch(r"[A-Za-z]{4}", raw):
        q = f'[out:json][timeout:15];nwr["aeroway"="aerodrome"]["icao"="{raw.upper()}"];out tags center;'
        els = _overpass(q)
    else:
        geo = weather.geocode(raw)
        if geo is None:
            return None
        lat, lon = geo
        hint_city = raw.strip().title()
        q = f'[out:json][timeout:15];nwr["aeroway"="aerodrome"]["iata"](around:45000,{lat},{lon});out tags center;'
        els = _overpass(q)

    el = _pick_aerodrome(els)
    if el is None:
        return None

    tags = el.get("tags") or {}
    center = el.get("center") or el
    lat, lon = float(center["lat"]), float(center["lon"])
    iata = tags["iata"].strip().upper()
    icao = (tags.get("icao") or "").strip().upper()
    name = (tags.get("name:en") or tags.get("name") or f"{iata} Airport").strip()[:120]

    tz = "UTC"
    try:
        r = requests.get(
            OPEN_METEO_TZ,
            params={"latitude": lat, "longitude": lon, "timezone": "auto", "current": "temperature_2m"},
            timeout=10,
        )
        if r.status_code == 200:
            tz = r.json().get("timezone") or "UTC"
    except (requests.RequestException, ValueError):
        pass

    country_code, country_name = "XX", ""
    city = hint_city or (tags.get("addr:city") or "").strip() or ""
    try:
        r = requests.get(
            NOMINATIM_REVERSE,
            params={"format": "json", "lat": lat, "lon": lon, "zoom": 10, "accept-language": "en"},
            headers={"User-Agent": USER_AGENT},
            timeout=10,
        )
        if r.status_code == 200:
            addr = r.json().get("address") or {}
            country_code = (addr.get("country_code") or "XX").upper()[:2]
            country_name = (addr.get("country") or "")[:80]
            if not city:
                city = (
                    addr.get("city")
                    or _city_from_name(name)
                    or addr.get("town")
                    or addr.get("municipality")
                    or addr.get("state")
                    or name
                )
    except (requests.RequestException, ValueError):
        pass
    city = (city or _city_from_name(name) or name)[:80]

    return {
        "iata": iata,
        "icao": icao if re.fullmatch(r"[A-Z]{4}", icao) else f"X{iata}",
        "name": name,
        "city": city,
        "country": country_name or country_code,
        "country_code": country_code,
        "lang": _SITE_COUNTRY_LANG.get(country_code),
        "timezone": tz[:64],
        "lat": lat,
        "lon": lon,
        "in_eu": country_code in _EU_CODES,
        "in_schengen": country_code in _SCHENGEN_CODES,
        "currency": _CURRENCIES.get(country_code, "USD"),
    }


def _find_existing_in_db(db: Session, query: str) -> dict | None:
    """Return an airport dict if `query` already exists in the PostgreSQL airports table."""
    from app.models import Airport, Country

    raw = query.strip()
    upper = raw.upper()
    row = None
    if len(upper) == 3:
        row = db.get(Airport, upper)
    elif len(upper) == 4:
        row = db.scalar(select(Airport).where(Airport.icao == upper))
    if row is None:
        row = db.scalar(select(Airport).where(Airport.city.ilike(raw)))
    if row is None:
        return None
    country = db.get(Country, row.country_code)
    return {
        "iata": row.iata,
        "icao": row.icao,
        "name": row.name,
        "city": row.city,
        "country": country.name if country else row.country_code,
        "country_code": row.country_code,
        "lang": _SITE_COUNTRY_LANG.get(row.country_code),
        "timezone": row.timezone,
        "lat": row.lat,
        "lon": row.lon,
    }


def _persist_and_sync(db: Session, info: dict, sync_osm: bool) -> None:
    """Upsert Country + Airport into PostgreSQL and optionally sync OSM services & city routes."""
    from app.models import Airport, Country
    from app.service.osm_import import sync_airport
    from app.service.transport_import import sync_transport

    country = db.get(Country, info["country_code"])
    if country is None:
        country = Country(
            code=info["country_code"],
            name=info["country"][:80],
            in_eu=info["in_eu"],
            in_schengen=info["in_schengen"],
            currency=info["currency"][:3],
        )
        db.add(country)

    airport = db.get(Airport, info["iata"])
    if airport is None:
        # Guard against duplicate ICAO from an alias IATA
        by_icao = db.scalar(select(Airport).where(Airport.icao == info["icao"]))
        if by_icao is not None:
            airport = by_icao
        else:
            airport = Airport(
                iata=info["iata"],
                icao=info["icao"],
                name=info["name"],
                city=info["city"],
                country_code=info["country_code"],
                timezone=info["timezone"],
                lat=info["lat"],
                lon=info["lon"],
            )
            db.add(airport)
    db.commit()

    if sync_osm and re.fullmatch(r"[A-Z]{4}", airport.icao) and not airport.icao.startswith("X"):
        try:
            sync_airport(db, airport)
        except Exception:
            log.warning("Auto-onboard OSM services sync failed for %s", airport.iata, exc_info=True)
        try:
            sync_transport(db, airport)
        except Exception:
            log.warning("Auto-onboard OSM transport sync failed for %s", airport.iata, exc_info=True)


def onboard_airport(query: str, db: Session | None = None, sync_osm: bool = True) -> dict | None:
    """Find or automatically onboard an airport by IATA, ICAO, or city name.

    Returns the API airport dict on success, or None if no airport could be discovered.
    """
    from app.routes.v1.endpoints.airports import AIRPORTS

    raw = (query or "").strip()
    if not raw:
        return None
    upper = raw.upper()

    # 1) Fast path: static seeded list or runtime cache
    for a in AIRPORTS:
        if a["iata"] == upper or a["city"].lower() == raw.lower():
            return a
    cached = _RUNTIME_AIRPORTS.get(upper)
    if cached is not None:
        return _to_api_dict(cached)
    for a in _RUNTIME_AIRPORTS.values():
        if a["icao"] == upper or a["city"].lower() == raw.lower():
            return _to_api_dict(a)

    # 2) Check PostgreSQL (if running)
    own_session = None
    if db is None:
        try:
            from app.core.database import SessionLocal
            own_session = SessionLocal()
            db = own_session
        except Exception:
            db = None

    try:
        has_real_db = db is not None and hasattr(db, "commit") and hasattr(db, "scalar")
        if has_real_db:
            try:
                existing = _find_existing_in_db(db, raw)
                if existing is not None:
                    _RUNTIME_AIRPORTS[existing["iata"]] = existing
                    return _to_api_dict(existing)
            except SQLAlchemyError:
                has_real_db = False

        # 3) Discover live from OpenStreetMap + Open-Meteo + Nominatim
        info = discover_airport(raw)
        if info is None:
            return None

        _RUNTIME_AIRPORTS[info["iata"]] = info
        if has_real_db:
            try:
                _persist_and_sync(db, info, sync_osm=sync_osm)
            except SQLAlchemyError:
                log.warning("Auto-onboard DB persist skipped for %s (DB unavailable)", info["iata"])
                try:
                    db.rollback()
                except Exception:
                    pass
        log.info("Auto-onboarded airport %s (%s) — %s", info["iata"], info["icao"], info["name"])
        return _to_api_dict(info)
    finally:
        if own_session is not None:
            own_session.close()
