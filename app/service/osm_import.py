"""OpenStreetMap -> services table (uses app/osm.py from the scraper, unchanged).

Rules:
  - rows from OSM are matched by (osm_type, osm_id): new -> insert, known -> update
  - OSM rows of the airport that are gone from a fresh download -> deleted (place closed)
  - manual rows (osm_id IS NULL) are never touched
  - Overpass down / empty answer -> nothing is deleted, old data stays
"""
import logging
import re
import tempfile
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import osm
from app.models import Airport, Service, Source

log = logging.getLogger(__name__)

OSM_TITLE = "OpenStreetMap"
OSM_LICENSE = "ODbL, © OpenStreetMap contributors"
_OSM_URL = re.compile(r"openstreetmap\.org/(node|way|relation)/(\d+)")
_FIELDS = ("category", "subtype", "name", "opening_hours", "details")


def fetch_places(icao: str) -> list[dict] | None:
    """Fresh download for one airport (ignores the scraper's disk cache). None = Overpass failed."""
    with tempfile.TemporaryDirectory() as tmp:
        if osm.load_osm(icao, data_dir=tmp) is None:
            return None
        places = []
        for category in osm.CATEGORIES:
            result = osm.get_services(icao, category, limit=10_000, data_dir=tmp, fetch_if_missing=False)
            for item in (result or {}).get("items", []):
                m = _OSM_URL.search(item.get("source_url") or "")
                if m:
                    places.append({**item, "category": category,
                                   "osm_type": m.group(1), "osm_id": int(m.group(2))})
        return places


def _source(db: Session, url: str, now: datetime) -> Source:
    src = db.scalar(select(Source).where(Source.url == url))
    if src is None:
        src = Source(url=url, title=OSM_TITLE, license=OSM_LICENSE, checked_at=now.date())
        db.add(src)
    src.checked_at = now.date()
    src.updated_at = now  # marks "last OSM sync" even when nothing changed
    return src


def sync_airport(db: Session, airport: Airport, places: list[dict] | None = None) -> dict:
    """Bring OSM rows of one airport in line with OpenStreetMap. Returns counters."""
    if places is None:
        places = fetch_places(airport.icao)
    if places is None:
        log.warning("OSM sync %s: Overpass unavailable, keeping old data", airport.iata)
        return {"airport": airport.iata, "status": "failed"}

    existing = {
        (s.osm_type, s.osm_id): s
        for s in db.scalars(select(Service).where(
            Service.airport_iata == airport.iata, Service.osm_id.is_not(None)))
    }
    if not places and existing:
        log.warning("OSM sync %s: empty answer, keeping %d old rows", airport.iata, len(existing))
        return {"airport": airport.iata, "status": "empty"}

    now = datetime.now(timezone.utc)
    stats = {"airport": airport.iata, "status": "ok", "added": 0, "updated": 0, "unchanged": 0, "removed": 0}
    seen = set()
    try:
        for p in places:
            key = (p["osm_type"], p["osm_id"])
            if key in seen:  # same element in two categories -> keep the first
                continue
            seen.add(key)
            src = _source(db, p["source_url"], now)
            values = {f: p.get(f) for f in _FIELDS}
            row = existing.get(key)
            if row is None:
                db.add(Service(airport_iata=airport.iata, osm_type=key[0], osm_id=key[1],
                               source=src, **values))
                stats["added"] += 1
            elif any(getattr(row, f) != v for f, v in values.items()):
                for f, v in values.items():
                    setattr(row, f, v)
                stats["updated"] += 1
            else:
                stats["unchanged"] += 1
        for key, row in existing.items():
            if key not in seen:
                db.delete(row)
                stats["removed"] += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    log.info("OSM sync %s: +%d ~%d =%d -%d", airport.iata, stats["added"], stats["updated"],
             stats["unchanged"], stats["removed"])
    return stats


def last_sync(db: Session, iata: str) -> datetime | None:
    """When OSM data of this airport was last synced (None = never)."""
    ts = db.scalar(
        select(func.max(Source.updated_at))
        .join(Service, Service.source_id == Source.id)
        .where(Service.airport_iata == iata, Service.osm_id.is_not(None))
    )
    if ts is not None and ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts


def is_due(db: Session, iata: str, hours: int, now: datetime | None = None) -> bool:
    ts = last_sync(db, iata)
    now = now or datetime.now(timezone.utc)
    return ts is None or (now - ts).total_seconds() >= hours * 3600
