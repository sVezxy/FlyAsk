"""Download Košice Airport POIs from OpenStreetMap (Overpass API) once.

Usage:  python scripts/fetch_osm.py
Writes data/raw/osm_LZKZ.json (raw) and data/docs/osm.jsonl (knowledge base).
Data © OpenStreetMap contributors, ODbL – keep the attribution in README.
"""
import json
from datetime import date

import requests

QUERY = """
[out:json][timeout:60];
area["aeroway"="aerodrome"]["icao"="LZKZ"]->.a;
nwr(area.a)[~"^(amenity|shop)$"~"."];
out center tags;
"""


def to_doc(el: dict, today: str) -> dict:
    """One OSM element -> one knowledge document."""
    tags = el.get('tags', {})
    kind = tags.get('amenity') or tags.get('shop')
    name = tags.get('name', kind)
    hours = tags.get('opening_hours', 'opening hours not available in OpenStreetMap')
    return {
        'id': f"osm-{el['type']}-{el['id']}",
        'category': 'service',
        'airport': 'KSC',
        'title': f'{name} ({kind})',
        'text': f'{name} is a {kind} at Košice Airport. Opening hours: {hours}.',
        'url': f"https://www.openstreetmap.org/{el['type']}/{el['id']}",
        'updated': today,
        'license': 'ODbL, © OpenStreetMap contributors',
        'lang': 'en',
    }


def main() -> None:
    r = requests.post('https://overpass-api.de/api/interpreter', data={'data': QUERY}, timeout=90)
    r.raise_for_status()
    elements = r.json()['elements']
    with open('data/raw/osm_LZKZ.json', 'w', encoding='utf-8') as f:
        json.dump(elements, f, ensure_ascii=False, indent=2)

    today = date.today().isoformat()
    with open('data/docs/osm.jsonl', 'w', encoding='utf-8') as out:
        for el in elements:
            out.write(json.dumps(to_doc(el, today), ensure_ascii=False) + '\n')
    print(f'# {len(elements)} objects, '
          f"{sum('opening_hours' in e.get('tags', {}) for e in elements)} with opening hours")


if __name__ == '__main__':
    main()
