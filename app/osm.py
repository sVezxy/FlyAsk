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
                # A "remark" means Overpass stopped early (timeout, memory): the list is
                # incomplete, and importing it would delete places that still exist.
                if (isinstance(body, dict) and isinstance(body.get("elements"), list)
                        and not body.get("remark")):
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


def _classify(tags: dict) -> str | None:
    """Map OSM tags to one of the 5 reliable service categories, or None."""
    amenity = tags.get("amenity", "")
    shop = tags.get("shop", "")
    for cat, amenities in CATEGORIES.items():
        if amenity in amenities:
            if cat == "parking_and_cars" and tags.get("access") in ("private", "no"):
                return None
            return cat
    if shop and shop not in ("vacant", "car_repair"):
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
        "total_found": len(items),
        "items": items[: max(0, limit)],
    }


def get_transport(
    icao: str,
    limit: int = 15,
    data_dir: Path | str = DATA_DIR,
    fetch_if_missing: bool = True,
) -> dict | None:
    """Return deduplicated bus/train stops and route lines near the airport."""
    data = load_osm(icao, data_dir=data_dir, fetch_if_missing=fetch_if_missing)
    if data is None:
        return None

    stops: dict[str, dict] = {}
    routes: dict[tuple[str, str], dict] = {}

    for el in data["elements"]:
        tags = el.get("tags") or {}
        if (tags.get("highway") == "bus_stop" or tags.get("railway") in ("station", "halt")) and tags.get("name"):
            kind = "train" if tags.get("railway") else "bus"
            name = tags["name"].strip()
            stops.setdefault(
                f"{kind}:{name.lower()}",
                {"name": name, "kind": kind, "source_url": _osm_url(el)},
            )
        elif tags.get("type") == "route" and tags.get("route") in _TRANSIT_ROUTES:
            route_type = tags["route"]
            ref = tags.get("ref") or None
            key = (route_type, (ref or tags.get("name") or str(el.get("id"))).lower())
            item = {
                "type": route_type,
                "ref": ref,
                "from": tags.get("from") or None,
                "to": tags.get("to") or None,
                "source_url": _osm_url(el),
            }
            if key not in routes or (item["from"] and item["to"] and not routes[key]["to"]):
                routes[key] = item

    sorted_stops = sorted(stops.values(), key=lambda s: (s["kind"], s["name"].lower()))
    sorted_routes = sorted(
        routes.values(),
        key=lambda r: (r["type"], (r["ref"] or r["to"] or "").lower()),
    )
    return {
        "icao": icao.strip().upper(),
        "stops": sorted_stops[: max(0, limit)],
        "routes": sorted_routes[: max(0, limit)],
    }


# --------------------------------------------------------------------------- city routes
# Public transport from the airport to the city centre (no trains: the passenger wants
# "which bus/tram, where to get off"). Separate query, get_transport above is unchanged.

CITY_MODES = ("bus", "trolleybus", "tram", "subway", "light_rail")
AIRPORT_STOP_KM = 2.0    # a route stop this close to the airport = it serves the airport
CENTRE_KM = 2.5          # ...and this close to the city centre = it goes to the centre
MAX_ROUTE_KM = 60        # a stop farther than this from the airport = intercity line, skip


def _km(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Distance in km (equirectangular, plenty for a few dozen km)."""
    from math import cos, radians, hypot
    lat = radians((a[0] + b[0]) / 2)
    return 6371 * hypot(radians(b[0] - a[0]), radians(b[1] - a[1]) * cos(lat))


def _is_stop_role(role: str) -> bool:
    """Route member roles of stops: "", stop, platform, forward_stop, stop_exit_only..."""
    return role == "" or "stop" in role or "platform" in role


def _fetch_city_routes(icao: str) -> dict | None:
    """Routes through stops near the terminals, their stop nodes, and nearby cities."""
    modes = "|".join(CITY_MODES)
    query = (
        f"[out:json][timeout:{TIMEOUT}];\n"
        f'(way["aeroway"="aerodrome"]["icao"="{icao}"];'
        f'relation["aeroway"="aerodrome"]["icao"="{icao}"];)->.ap;\n'
        ".ap out center tags;\n"
        ".ap map_to_area->.a;\n"
        'nwr["aeroway"="terminal"](area.a)->.t;\n'
        '(node["highway"="bus_stop"](area.a); node["highway"="bus_stop"](around.t:400);\n'
        ' node["public_transport"~"^(platform|stop_position)$"](area.a);\n'
        ' node["public_transport"~"^(platform|stop_position)$"](around.t:400);)->.s;\n'
        f'rel(bn.s)["type"="route"]["route"~"^({modes})$"]->.r;\n'
        ".r out body;\n"
        "node(r.r);\nout body;\n"
        'node["place"="city"](around.ap:50000);\nout body;'
    )
    for endpoint in OVERPASS_URLS:
        try:
            resp = requests.post(endpoint, data={"data": query},
                                 headers={"User-Agent": USER_AGENT}, timeout=TIMEOUT + 5)
            if resp.status_code == 200:
                body = resp.json()
                if (isinstance(body, dict) and isinstance(body.get("elements"), list)
                        and not body.get("remark")):
                    return body
        except (requests.RequestException, ValueError):
            continue
    return None


def city_routes_from_osm(data: dict) -> dict | None:
    """Pure part (testable offline): OSM answer -> routes airport -> city centre.

    None = airport not found in the answer. Otherwise {"city", "routes": [...]}, routes may be [].
    """
    els = data.get("elements") or []
    airport = next((e for e in els if (e.get("tags") or {}).get("aeroway") == "aerodrome"), None)
    if not airport or "center" not in airport:
        return None
    ap = (airport["center"]["lat"], airport["center"]["lon"])
    nodes = {e["id"]: e for e in els if e.get("type") == "node" and "lat" in e}

    cities = [e for e in els if e.get("type") == "node" and "lat" in e
              and (e.get("tags") or {}).get("place") == "city"]
    if not cities:
        return {"city": None, "routes": []}
    city = min(cities, key=lambda e: _km(ap, (e["lat"], e["lon"])))
    centre = (city["lat"], city["lon"])
    city_tags = city.get("tags") or {}

    best: dict[tuple[str, str], dict] = {}
    for rel in (e for e in els if e.get("type") == "relation"):
        tags = rel.get("tags") or {}
        if tags.get("route") not in CITY_MODES:
            continue
        stops = [nodes[m["ref"]] for m in rel.get("members", [])
                 if m.get("type") == "node" and m["ref"] in nodes
                 and _is_stop_role(m.get("role", ""))]
        if not stops:
            continue
        dist_ap = [_km(ap, (n["lat"], n["lon"])) for n in stops]
        if max(dist_ap) > MAX_ROUTE_KM:
            continue                                        # intercity line
        i_ap = next((i for i, d in enumerate(dist_ap) if d <= AIRPORT_STOP_KM), None)
        if i_ap is None:
            continue
        after = stops[i_ap + 1:]                            # direction: away from the airport
        if not after:
            continue
        dist_c = [_km(centre, (n["lat"], n["lon"])) for n in after]
        j = min(range(len(after)), key=dist_c.__getitem__)
        if dist_c[j] > CENTRE_KM:
            continue                                        # does not reach the centre
        exit_stop = (after[j].get("tags") or {}).get("name")
        # platform + stop_position of one stop share a name: count stops by name
        ap_name = (stops[i_ap].get("tags") or {}).get("name")
        n_stops = len({(n.get("tags") or {}).get("name") or n["id"] for n in after[: j + 1]} - {ap_name})
        ref = tags.get("ref") or None
        item = {
            "mode": tags["route"],
            "ref": ref,
            "name": tags.get("name") or None,
            "to": tags.get("to") or None,
            "operator": tags.get("operator") or tags.get("network") or None,
            "exit_stop": exit_stop,
            "exit_km": round(dist_c[j], 1),
            "stops": n_stops,
            "duration": tags.get("duration") or None,
            "osm_id": rel["id"],
            "source_url": _osm_url(rel),
        }
        key = (item["mode"], (ref or item["name"] or str(rel["id"])).lower())
        if key not in best or (item["exit_km"], item["stops"]) < (best[key]["exit_km"], best[key]["stops"]):
            best[key] = item

    order = {m: i for i, m in enumerate(("subway", "light_rail", "tram", "trolleybus", "bus"))}
    routes = sorted(best.values(), key=lambda r: (order[r["mode"]], r["stops"], r["ref"] or ""))
    return {"city": city_tags.get("name:en") or city_tags.get("name"), "routes": routes}


def get_city_routes(icao: str) -> dict | None:
    """Fresh download + filtering. None = Overpass failed or airport not in OSM."""
    if not isinstance(icao, str) or not re.fullmatch(r"[A-Za-z]{4}", icao.strip()):
        return None
    data = _fetch_city_routes(icao.strip().upper())
    return city_routes_from_osm(data) if data is not None else None
