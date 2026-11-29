"""Flight lookup endpoints (wrap app.avionio.get_flight)."""

from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException

from app import avionio

router = APIRouter(prefix="/flights", tags=["flights"])


def today_in(tz: str | None) -> date:
    """Today's date at the airport (UTC if the time zone is unknown)."""
    return datetime.now(ZoneInfo(tz) if tz else timezone.utc).date()


def flight_date(data: dict) -> date | None:
    """'28 Nov 2026' from avionio -> date; None if missing/unparseable."""
    try:
        return datetime.strptime((data.get("date") or "").strip(), "%d %b %Y").date()
    except ValueError:
        return None


def board_date(day_month: str, today: date) -> date | None:
    """'29 Nov' from a board row -> date, picking the year closest to today (Dec/Jan safe)."""
    try:
        d = datetime.strptime(f"{day_month.strip()} {today.year}", "%d %b %Y").date()
    except ValueError:
        return None
    if d - today > timedelta(days=180):
        d = d.replace(year=d.year - 1)
    elif today - d > timedelta(days=180):
        d = d.replace(year=d.year + 1)
    return d


def is_outdated(data: dict, tz: str | None) -> bool:
    """avionio shows the *nearest* occurrence, often yesterday's. True if that is before today."""
    d = flight_date(data)
    return d is not None and d < today_in(tz)


def _minutes(hhmm: str | None) -> int | None:
    """'14:50' -> 890; None/invalid -> None."""
    if not hhmm or ":" not in hhmm:
        return None
    try:
        h, m = hhmm.split(":", 1)
        return int(h) * 60 + int(m)
    except ValueError:
        return None


def delay_minutes(scheduled: str | None, actual: str | None) -> int | None:
    """Delay in minutes between scheduled and actual HH:MM (handles midnight)."""
    s, a = _minutes(scheduled), _minutes(actual)
    if s is None or a is None:
        return None
    diff = a - s
    if diff < -12 * 60:  # e.g. 23:50 -> 00:20 next day
        diff += 24 * 60
    elif diff > 12 * 60:  # landed early across midnight
        diff -= 24 * 60
    return diff


def with_delay(data: dict) -> dict:
    """Add delay_min to each leg and fetched_at (UTC) to a get_flight() result."""
    out = dict(data)
    for leg in ("departure", "arrival"):
        if isinstance(out.get(leg), dict):
            out[leg] = {
                **out[leg],
                "delay_min": delay_minutes(
                    out[leg].get("scheduled_time"), out[leg].get("actual_time")
                ),
            }
    out["fetched_at"] = datetime.now(timezone.utc).isoformat()
    return out


def fetch_flight(number: str) -> dict:
    data = avionio.get_flight(number)
    if data is None:
        raise HTTPException(404, f"Рейс {number} не знайдено або дані недоступні")
    out = with_delay(data)
    out["outdated"] = is_outdated(data, None)  # refined with the airport's time zone in airports.py
    return out


@router.get("/{number}")
def get_flight(number: str) -> dict:
    return fetch_flight(number)
