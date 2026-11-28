"""Flight lookup endpoints (wrap app.avionio.get_flight)."""

from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException

from app import avionio

router = APIRouter(prefix="/flights", tags=["flights"])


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
    return with_delay(data)


@router.get("/{number}")
def get_flight(number: str) -> dict:
    return fetch_flight(number)
