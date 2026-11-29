"""Weather for the airport page widget: Open-Meteo (free, no API key, CC BY 4.0).

Only hourly numbers come from Open-Meteo; the page turns them into words and tips.
The chat has its own tool (feat/scrapers) and does not use this module.
"""
import logging
import time
from datetime import datetime, timedelta

import requests

log = logging.getLogger(__name__)

FORECAST_URL = 'https://api.open-meteo.com/v1/forecast'
GEOCODE_URL = 'https://geocoding-api.open-meteo.com/v1/search'
SOURCE = {'title': 'Open-Meteo', 'url': 'https://open-meteo.com/'}
HOURLY = 'temperature_2m,precipitation,precipitation_probability,weather_code,wind_speed_10m'
MAX_DAYS = 16            # Open-Meteo forecast horizon
CACHE_TTL = 900          # 15 min: the forecast changes slowly, the page refreshes often

_cache: dict[str, tuple[float, object]] = {}


def clear_cache() -> None:
    _cache.clear()


def _get(url: str, params: dict) -> dict | None:
    """GET JSON with a small in-memory cache; None on any network/format error."""
    key = url + '?' + '&'.join(f'{k}={params[k]}' for k in sorted(params))
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_TTL:
        return hit[1]
    try:
        r = requests.get(url, params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
    except (requests.RequestException, ValueError) as e:
        log.warning('open-meteo failed: %s', e)
        return None
    _cache[key] = (time.time(), data)
    return data


def kind(code: int | None) -> str:
    """WMO weather code -> one word the page translates (clear, rain, snow...)."""
    if code is None:
        return 'unknown'
    if code == 0:
        return 'clear'
    if code in (1, 2):
        return 'partly'
    if code == 3:
        return 'cloudy'
    if code in (45, 48):
        return 'fog'
    if 51 <= code <= 57:
        return 'drizzle'
    if 61 <= code <= 67:
        return 'rain'
    if 71 <= code <= 77 or code in (85, 86):
        return 'snow'
    if 80 <= code <= 82:
        return 'showers'
    if code >= 95:
        return 'thunder'
    return 'unknown'


def geocode(city: str) -> tuple[float, float] | None:
    """City name -> (lat, lon), the most populated match (London, not London, Ontario)."""
    if not (city or '').strip():
        return None
    data = _get(GEOCODE_URL, {'name': city.strip(), 'count': 5, 'language': 'en'})
    results = (data or {}).get('results') or []
    if not results:
        return None
    hit = max(results, key=lambda r: r.get('population') or 0)
    return hit['latitude'], hit['longitude']


def _hours(data: dict) -> list[dict]:
    h = data['hourly']
    return [{
        'time': h['time'][i],
        'temp': h['temperature_2m'][i],
        'kind': kind(h['weather_code'][i]),
        'precip': h['precipitation'][i],
        'prob': h['precipitation_probability'][i],
        'wind': h['wind_speed_10m'][i],
    } for i in range(len(h['time']))]


def now_and_next(lat: float, lon: float, hours: int = 6) -> dict | None:
    """Current weather and the next hours (local time of the place)."""
    data = _get(FORECAST_URL, {
        'latitude': round(lat, 3), 'longitude': round(lon, 3), 'timezone': 'auto',
        'current': 'temperature_2m,precipitation,weather_code,wind_speed_10m',
        'hourly': HOURLY, 'forecast_hours': hours + 1,
    })
    try:
        cur = data['current']
        return {
            'current': {'time': cur['time'], 'temp': cur['temperature_2m'], 'kind': kind(cur['weather_code']),
                        'precip': cur['precipitation'], 'wind': cur['wind_speed_10m']},
            'hours': _hours(data)[1:],          # the first one is the current hour
        }
    except (TypeError, KeyError, IndexError):
        return None


def around(lat: float, lon: float, at: datetime, before: int = 1, after: int = 4) -> list[dict] | None:
    """Hours around a local time `at` (e.g. landing): `before` hours earlier .. `after` hours later.

    [] if `at` is beyond the forecast horizon, None if Open-Meteo is unavailable.
    """
    start = at.replace(minute=0, second=0, microsecond=0) - timedelta(hours=before)
    end = start + timedelta(hours=before + after)
    if start.date() > datetime.now().date() + timedelta(days=MAX_DAYS - 1):
        return []
    data = _get(FORECAST_URL, {
        'latitude': round(lat, 3), 'longitude': round(lon, 3), 'timezone': 'auto', 'hourly': HOURLY,
        'start_hour': start.strftime('%Y-%m-%dT%H:%M'), 'end_hour': end.strftime('%Y-%m-%dT%H:%M'),
    })
    try:
        return _hours(data)
    except (TypeError, KeyError, IndexError):
        return None
