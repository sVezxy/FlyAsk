"""Scraper for public flight boards and flight pages on avionio.com.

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


_DEPARTURE_RE = re.compile(
    r"Departure (\w{3}) • .*? "
    r"Scheduled (\S+)(?: (\d{1,2} \w{3}))? "
    r"(\w+) (\S+)(?: (\d{1,2} \w{3}))? "
    r"(.+?) Terminal (.+?) Gate (.+?) Check-in"
)

_ARRIVAL_RE = re.compile(
    r"Arrival (\w{3}) • .*? "
    r"Scheduled (\S+)(?: (\d{1,2} \w{3}))? "
    r"(\w+) (\S+)(?: (\d{1,2} \w{3}))? "
    r"(.+?) Terminal (.+?) Gate (.+?) Baggage"
)


def _normalize_flight_slug(flight: str) -> str | None:
    """Convert 'w9-5454', 'W95454', or 'OS 277' into avionio slug 'w9-5454'."""
    if not isinstance(flight, str):
        return None
    text = flight.strip().lower()
    if not text or "?" in text or "/" in text:
        return None

    match = re.fullmatch(r"([a-z0-9]{2,3})[-\s]+(\d{1,4}[a-z]?)", text)
    if match and re.search(r"[a-z]", match.group(1)):
        return f"{match.group(1)}-{match.group(2)}"

    match = re.fullmatch(r"([a-z]{2}|[a-z]\d|\d[a-z])(\d{1,4}[a-z]?)", text)
    if match:
        return f"{match.group(1)}-{match.group(2)}"

    return None


def _clean_value(value: str | None) -> str | None:
    """Convert avionio placeholders ('--', '--:--') into None."""
    if value is None:
        return None
    cleaned = value.strip()
    return None if not cleaned or cleaned in ("--", "--:--", "-") else cleaned


def _extract_main_html(html_text: str) -> str | None:
    """Return inner HTML of the <main> element on a flight page."""
    match = re.search(
        r"<main\b[^>]*>(.*?)</main>", html_text, re.DOTALL | re.IGNORECASE
    )
    return match.group(1) if match else None


def _extract_city(card_html: str, section: str) -> str | None:
    """Extract city name from the <h2> heading under Departure or Arrival."""
    pattern = rf"\b{section}\b[^<]*</[^>]+>\s*<h2\b[^>]*>(.*?)</h2>"
    match = re.search(pattern, card_html, re.DOTALL | re.IGNORECASE)
    if not match:
        return None
    heading = _clean_text(match.group(1))
    return heading.split("•", 1)[1].strip() if "•" in heading else None


def _parse_leg(match: re.Match, city: str | None, extra_key: str) -> dict:
    """Build a departure or arrival dict from a regex match."""
    return {
        "airport": match.group(1).upper(),
        "city": city,
        "scheduled_time": _clean_value(match.group(2)),
        "scheduled_date": _clean_value(match.group(3)),
        "status": match.group(4),
        "actual_time": _clean_value(match.group(5)),
        "actual_date": _clean_value(match.group(6)),
        "terminal": _clean_value(match.group(7)),
        "gate": _clean_value(match.group(8)),
        extra_key: _clean_value(match.group(9)),
    }


def _parse_flight_page(html_text: str, slug: str) -> dict | None:
    """Parse live flight details from an avionio flight page, or return None."""
    main_html = _extract_main_html(html_text)
    if main_html is None:
        return None

    card_html = main_html.split("Flight history", 1)[0]
    card_text = _clean_text(card_html)

    dep_match = _DEPARTURE_RE.search(card_text)
    arr_match = _ARRIVAL_RE.search(card_text)
    if not dep_match or not arr_match:
        return None

    flight_no = slug.replace("-", "").upper()
    airline = None
    flight_date = None
    title_match = re.search(
        r"Live status:\s+Flight\s+(\S+)\s+(.+?)\s+(\d{1,2}\s+\w{3}\s+\d{4})",
        card_text,
    )
    if title_match:
        flight_no = title_match.group(1)
        airline = title_match.group(2).strip()
        flight_date = title_match.group(3)

    badge_match = re.search(
        r"<p\b[^>]*\bclass=([\"'])[^\"']*\bsc\b[^\"']*\1[^>]*>(.*?)</p>",
        card_html,
        re.DOTALL | re.IGNORECASE,
    )
    live_status = _clean_text(badge_match.group(2)) if badge_match else None

    return {
        "flight": flight_no,
        "flight_slug": slug,
        "airline": airline,
        "status": live_status or None,
        "date": flight_date,
        "source_url": f"{BASE_URL}/en/flight/{slug}",
        "departure": _parse_leg(
            dep_match, _extract_city(card_html, "Departure"), "checkin"
        ),
        "arrival": _parse_leg(
            arr_match, _extract_city(card_html, "Arrival"), "baggage"
        ),
    }


def get_flight(flight: str) -> dict | None:
    """Fetch and parse live details for the nearest occurrence of a flight.

    Accepts a slug ('w9-5454') or flight number ('W95454', 'OS 277').
    Unpublished fields (gate, terminal, actual time) are returned as None.
    """
    slug = _normalize_flight_slug(flight)
    if slug is None:
        return None

    html_text = _fetch(f"{BASE_URL}/en/flight/{slug}")
    if html_text is None:
        return None

    return _parse_flight_page(html_text, slug)

