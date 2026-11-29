"""OpenStreetMap (Overpass API) loader for reliable airport data.

Uses local disk cache data/{ICAO}/osm.json when present, and dynamically fetches
and caches data for any new ICAO code if missing. All errors return None.
"""

import json
from pathlib import Path
import re

import requests

DATA_DIR = Path("data")
USER_AGENT = "AskTheAirport/0.1 (hackathon passenger assistant)"
OVERPASS_URLS = (
    "https://overpass.openstreetmap.fr/api/interpreter",
    "https://overpass-api.de/api/interpreter",
)
TIMEOUT = 20

CATEGORIES = {
    "food_and_drinks": {"cafe", "restaurant", "fast_food", "bar", "pub"},
    "shops": set(),
    "cash": {"atm", "bank", "bureau_de_change"},
    "parking_and_cars": {"parking", "car_rental", "taxi"},
    "pharmacy": {"pharmacy"},
}
_TRANSIT_ROUTES = {"bus", "train", "light_rail", "tram", "subway"}
_RAIL_ROUTES = {"train", "light_rail", "subway", "tram"}
_INTERCITY_COACHES = (
    "flixbus",
    "regiojet",
    "student agency",
    "eurolines",
    "blablacar",
    "polskibus",
    "slovak lines",
    "sindbad",
    "ecolines",
    "infobus",
)
_AIRPORT_WORDS = (
    "airport",
    "flughafen",
    "letisko",
    "letiště",
    "letiste",
    "aeroport",
    "aéroport",
    "aeropuerto",
    "aeroporto",
    "lotnisko",
    "repülőtér",
    "repuloter",
    "luchthaven",
)


def _osm_url(el: dict) -> str:
    """Return a verifiable OpenStreetMap URL for an element."""
    return f"https://www.openstreetmap.org/{el.get('type', 'node')}/{el.get('id', '')}"


def _fetch_osm(icao: str) -> dict | None:
    """Fetch services inside the airport polygon and transit within 400m of terminals."""
    query = (
        f"[out:json][timeout:{TIMEOUT}];\n"
        f'(way["aeroway"="aerodrome"]["icao"="{icao}"];'
        f'relation["aeroway"="aerodrome"]["icao"="{icao}"];)->.ap;\n'
        ".ap map_to_area->.a;\n(\n"
        '  nwr["amenity"~"^(cafe|restaurant|fast_food|bar|pub|atm|bank|'
        'bureau_de_change|parking|car_rental|taxi|pharmacy)$"](area.a);\n'
        '  nwr["shop"](area.a);\n'
        ");\nout tags center;\n"
        'nwr["aeroway"="terminal"](area.a)->.t;\n(\n'
        '  node["highway"="bus_stop"](area.a);\n'
        '  node["highway"="bus_stop"](around.t:400);\n'
        '  nwr["railway"~"^(station|halt)$"](area.a);\n'
        '  nwr["railway"~"^(station|halt)$"](around.t:400);\n'
        ")->.s;\n.s out tags center;\n"
        'rel(bn.s)["type"="route"]["route"~"^(bus|train|light_rail|tram|subway)$"];\nout tags;'
    )
    for endpoint in OVERPASS_URLS:
        try:
            resp = requests.post(
                endpoint,
                data={"data": query},
                headers={"User-Agent": USER_AGENT},
                timeout=TIMEOUT,
            )
            if resp.status_code == 200:
                body = resp.json()
                if isinstance(body, dict) and isinstance(body.get("elements"), list):
                    return body
        except (requests.RequestException, ValueError):
            continue
    return None


def load_osm(
    icao: str, data_dir: Path | str = DATA_DIR, fetch_if_missing: bool = True
) -> dict | None:
    """Load data/{ICAO}/osm.json from disk, or fetch and cache it if missing."""
    if not isinstance(icao, str) or not re.fullmatch(r"[A-Za-z]{4}", icao.strip()):
        return None
    code = icao.strip().upper()
    path = Path(data_dir) / code / "osm.json"

    if path.is_file():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("elements"), list):
                return data
        except (OSError, ValueError):
            return None
        return None

    if not fetch_if_missing:
        return None

    data = _fetch_osm(code)
    if data is not None:
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError:
            pass
    return data


def _osm_updated(data: dict) -> str | None:
    """Extract YYYY-MM-DD snapshot date from Overpass osm3s metadata."""
    ts = (data.get("osm3s") or {}).get("timestamp_osm_base", "")
    return ts[:10] if isinstance(ts, str) and len(ts) >= 10 else None


def _classify(tags: dict) -> str | None:
    """Map OSM tags to one of the 5 reliable service categories, or None."""
    amenity = tags.get("amenity", "")
    shop = tags.get("shop", "")
    for cat, amenities in CATEGORIES.items():
        if amenity in amenities:
            if cat == "parking_and_cars" and tags.get("access") in ("private", "no"):
                return None
            return cat
    if shop and shop not in ("vacant", "car_repair", "trade"):
        return "shops"
    return None


def get_services(
    icao: str,
    category: str,
    limit: int = 15,
    data_dir: Path | str = DATA_DIR,
    fetch_if_missing: bool = True,
) -> dict | None:
    """Return deduplicated services for a category (entries with opening_hours first)."""
    if not isinstance(category, str) or category not in CATEGORIES:
        return None
    data = load_osm(icao, data_dir=data_dir, fetch_if_missing=fetch_if_missing)
    if data is None:
        return None

    best: dict[str, tuple[tuple[int, int], dict]] = {}
    for el in data["elements"]:
        tags = el.get("tags") or {}
        if _classify(tags) != category:
            continue

        name = tags.get("name") or tags.get("brand") or tags.get("operator")
        if not name:
            if category == "pharmacy":
                name = "Pharmacy"
            elif category == "parking_and_cars" and (tags.get("charge") or tags.get("fee")):
                name = "Parking"
            else:
                continue

        notes = [tags["charge"]] if tags.get("charge") else []
        if not notes and category == "parking_and_cars" and tags.get("fee") in ("yes", "no"):
            notes.append(f"fee: {tags['fee']}")
        if tags.get("phone"):
            notes.append(tags["phone"])

        place = {
            "name": name.strip(),
            "subtype": tags.get("shop") or tags.get("amenity") or category,
            "opening_hours": tags.get("opening_hours") or None,
            "details": "; ".join(notes) if notes else None,
            "source_url": _osm_url(el),
        }
        key = place["name"].lower()
        score = (1 if place["opening_hours"] else 0, 1 if place["details"] else 0)
        if key not in best or score > best[key][0]:
            best[key] = (score, place)

    items = sorted(
        (p for _, p in best.values()),
        key=lambda p: (0 if p["opening_hours"] else 1, p["name"].lower()),
    )
    return {
        "icao": icao.strip().upper(),
        "category": category,
        "updated": _osm_updated(data),
        "total_found": len(items),
        "items": items[: max(0, limit)],
    }


def _is_intercity_coach(tags: dict) -> bool:
    """Return True for long-distance or cross-border coach services."""
    if tags.get("service") in ("long_distance", "international"):
        return True
    meta = " ".join(
        str(tags.get(k) or "") for k in ("network", "brand", "operator", "name")
    ).lower()
    return any(coach in meta for coach in _INTERCITY_COACHES)


def _mentions_airport(text: str | None) -> bool:
    """Return True if a stop/terminus name refers to the airport itself."""
    low = (text or "").lower()
    return any(word in low for word in _AIRPORT_WORDS)


def get_transport(
    icao: str,
    limit: int = 15,
    data_dir: Path | str = DATA_DIR,
    fetch_if_missing: bool = True,
) -> dict | None:
    """Return deduplicated local bus/train stops and city-bound routes near the airport."""
    data = load_osm(icao, data_dir=data_dir, fetch_if_missing=fetch_if_missing)
    if data is None:
        return None

    stops: dict[str, dict] = {}
    routes: dict[tuple[str, str], tuple[tuple[int, int, int], dict]] = {}

    for el in data["elements"]:
        tags = el.get("tags") or {}
        if (
            tags.get("highway") == "bus_stop"
            or tags.get("railway") in ("station", "halt", "platform")
        ) and tags.get("name"):
            kind = "train" if tags.get("railway") else "bus"
            name = tags["name"].strip()
            stops.setdefault(
                f"{kind}:{name.lower()}",
                {"name": name, "kind": kind, "source_url": _osm_url(el)},
            )
        elif tags.get("type") == "route" and tags.get("route") in _TRANSIT_ROUTES:
            if _is_intercity_coach(tags):
                continue
            route_type = tags["route"]
            ref = tags.get("ref") or None
            from_stop = tags.get("from") or None
            to_stop = tags.get("to") or None
            from_ap = _mentions_airport(from_stop)
            to_ap = _mentions_airport(to_stop)
            # Skip internal airport-to-airport shuttles (e.g. terminal -> parking lot)
            if from_ap and to_ap:
                continue

            key = (route_type, (ref or tags.get("name") or str(el.get("id"))).lower())
            item = {
                "type": route_type,
                "ref": ref,
                "network": tags.get("network") or None,
                "from": from_stop,
                "to": to_stop,
                "source_url": _osm_url(el),
            }
            # Prefer outbound direction (airport -> city) and complete metadata
            score = (
                1 if (from_ap and not to_ap) else 0,
                1 if (from_stop and to_stop) else 0,
                1 if item["network"] else 0,
            )
            if key not in routes or score > routes[key][0]:
                routes[key] = (score, item)

    def _route_sort_key(entry: dict) -> tuple:
        rail_rank = 0 if entry["type"] in _RAIL_ROUTES else 1
        ap_rank = 0 if (_mentions_airport(entry["from"]) or _mentions_airport(entry["to"])) else 1
        return (rail_rank, ap_rank, entry["type"], (entry["ref"] or entry["to"] or "").lower())

    sorted_stops = sorted(stops.values(), key=lambda s: (s["kind"], s["name"].lower()))
    sorted_routes = sorted((item for _, item in routes.values()), key=_route_sort_key)
    return {
        "icao": icao.strip().upper(),
        "updated": _osm_updated(data),
        "stops": sorted_stops[: max(0, limit)],
        "routes": sorted_routes[: max(0, limit)],
    }
