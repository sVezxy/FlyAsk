"""Scraper for public flight boards on avionio.com.

Standalone module using only requests, re, html, and time.
All errors (network, HTTP, invalid input, or parse failures) return None
instead of raising exceptions.
"""

import html
import re
import time

import requests

BASE_URL = "https://www.avionio.com"
USER_AGENT = "AskTheAirport/0.1 (hackathon passenger assistant)"
REQUEST_TIMEOUT = 10
CACHE_TTL = 120
VALID_BOARDS = ("departures", "arrivals")

# In-memory cache mapping URL -> (timestamp, raw_html).
_cache: dict[str, tuple[float, str]] = {}


def clear_cache() -> None:
    """Clear the in-memory HTTP response cache."""
    _cache.clear()


def _fetch(url: str) -> str | None:
    """Fetch raw HTML from avionio.com with caching and safe error handling.

    URLs containing '?' are rejected to comply with robots.txt.
    Returns HTML text on HTTP 200, or None on any failure.
    """
    if "?" in url:
        return None

    now = time.time()
    cached = _cache.get(url)
    if cached is not None:
        cached_at, body = cached
        if now - cached_at < CACHE_TTL:
            return body

    try:
        response = requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT,
        )
    except requests.RequestException:
        return None

    if response.status_code != 200 or not response.text:
        return None

    _cache[url] = (now, response.text)
    return response.text


def _clean_text(fragment: str) -> str:
    """Strip HTML tags, decode entities, and collapse whitespace."""
    no_tags = re.sub(r"<[^>]+>", " ", fragment)
    unescaped = html.unescape(no_tags)
    return re.sub(r"\s+", " ", unescaped).strip()


def _clean_airline(text: str) -> str:
    """Strip trailing codeshare partner count from airline text.

    Example: 'Austrian 1' -> 'Austrian'.
    """
    return re.sub(r"\s+\d+$", "", text).strip()


def _extract_cell(row_html: str, cell_class: str) -> str | None:
    """Return inner HTML of the first <td> matching the exact CSS class."""
    pattern = (
        r"<td\b[^>]*\bclass=([\"'])(?:[^\"']*\s)?"
        + re.escape(cell_class)
        + r"(?:\s[^\"']*)?\1[^>]*>(.*?)</td>"
    )
    match = re.search(pattern, row_html, re.DOTALL | re.IGNORECASE)
    return match.group(2) if match else None


def _extract_flight_slug(cell_html: str) -> str | None:
    """Extract flight slug (e.g. 'w9-5454') from an avionio flight link."""
    match = re.search(
        r"href=([\"'])(?:https?://www\.avionio\.com)?/en/flight/([a-z0-9-]+)\1",
        cell_html,
        re.IGNORECASE,
    )
    if not match:
        return None
    return match.group(2).lower()


def _parse_board(html_text: str) -> list[dict] | None:
    """Parse widget HTML into a list of main flights with attached codeshares.

    Rows without a flight cell ('tt-f'), such as 'Previous flights', are skipped.
    Rows with class 'tt-child' are attached to the preceding main flight.
    Returns None if no valid flights could be parsed.
    """
    row_pattern = re.compile(
        r"<tr\b[^>]*\bclass=([\"'])([^\"']*)\1[^>]*>(.*?)</tr>",
        re.DOTALL | re.IGNORECASE,
    )

    flights: list[dict] = []

    for match in row_pattern.finditer(html_text):
        classes = set(match.group(2).lower().split())
        if "tt-row" not in classes and "tt-child" not in classes:
            continue

        row_html = match.group(3)
        flight_cell = _extract_cell(row_html, "tt-f")
        if flight_cell is None:
            continue

        flight_number = _clean_text(flight_cell)
        if not flight_number:
            continue

        flight_slug = _extract_flight_slug(flight_cell)
        airline_cell = _extract_cell(row_html, "tt-al")
        airline = _clean_airline(_clean_text(airline_cell)) if airline_cell else ""

        if "tt-child" in classes:
            if flights:
                flights[-1]["codeshares"].append(
                    {
                        "flight": flight_number,
                        "flight_slug": flight_slug,
                        "airline": airline,
                    }
                )
            continue

        time_cell = _extract_cell(row_html, "tt-t")
        date_cell = _extract_cell(row_html, "tt-d")
        iata_cell = _extract_cell(row_html, "tt-i")
        city_cell = _extract_cell(row_html, "tt-ap")
        status_cell = _extract_cell(row_html, "tt-s")

        flights.append(
            {
                "time": _clean_text(time_cell) if time_cell else "",
                "date": _clean_text(date_cell) if date_cell else "",
                "airport_iata": _clean_text(iata_cell).upper() if iata_cell else "",
                "city": _clean_text(city_cell) if city_cell else "",
                "flight": flight_number,
                "flight_slug": flight_slug,
                "flight_url": (
                    f"{BASE_URL}/en/flight/{flight_slug}" if flight_slug else None
                ),
                "airline": airline,
                "status": _clean_text(status_cell) if status_cell else "",
                "codeshares": [],
            }
        )

    return flights if flights else None


def get_board(iata: str, board: str = "departures") -> dict | None:
    """Fetch and parse departures or arrivals board for an airport IATA code.

    Note: Board statuses on smaller airports (e.g. KSC) may lag behind live
    status; use the individual flight page when live status is required.

    Args:
        iata: Three-letter airport IATA code (e.g. 'KSC', 'VIE').
        board: Either 'departures' or 'arrivals'.

    Returns:
        Dict with keys 'airport', 'board', 'source_url', and 'flights',
        or None on invalid input, network failure, or parse failure.
    """
    if not isinstance(iata, str) or not isinstance(board, str):
        return None

    iata_clean = iata.strip().lower()
    board_clean = board.strip().lower()

    if not re.fullmatch(r"[a-z]{3}", iata_clean):
        return None
    if board_clean not in VALID_BOARDS:
        return None

    url = f"{BASE_URL}/widget/en/{iata_clean}/{board_clean}"
    html_text = _fetch(url)
    if html_text is None:
        return None

    flights = _parse_board(html_text)
    if flights is None:
        return None

    return {
        "airport": iata_clean.upper(),
        "board": board_clean,
        "source_url": url,
        "flights": flights,
    }
