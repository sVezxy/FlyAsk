"""Build everything the assistant knows about ONE airport, from open APIs only.

Usage:  python scripts/build_airport.py LZKZ      (any ICAO code, e.g. LOWW)
Then:   AIRPORT_ICAO=LZKZ python -m app.knowledge   and restart the server.

Writes data/<ICAO>/:
  osm.json             OpenStreetMap: the airport, terminal, services, nearby stops and bus/train lines
  profile.json         name, IATA, phone, website, coordinates (OSM), time zone (Open-Meteo),
                       country, local language, EU member (Wikidata)
  docs/eu_rules.jsonl  EU rules for passengers (Your Europe, europa.eu), in English and the local language

Sources: © OpenStreetMap contributors (ODbL), Open-Meteo (CC BY 4.0), Wikidata (CC0),
         Your Europe © European Union (reuse authorised). Keep the attribution in README.
"""
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

import requests

HEADERS = {'User-Agent': 'ask-the-airport-hackathon'}

OVERPASS_SERVERS = [
    'https://overpass.openstreetmap.fr/api/interpreter',
    'https://overpass-api.de/api/interpreter',
    'https://overpass.kumi.systems/api/interpreter',
]

# ICAO is put in by .replace(), because Overpass QL itself uses braces
OVERPASS_QUERY = """
[out:json][timeout:90];
area["aeroway"="aerodrome"]["icao"="ICAO"]->.a;
way(area.a)["aeroway"="terminal"]->.t;
nwr(around.t:400)["public_transport"="platform"]->.p;
(
  nwr["aeroway"="aerodrome"]["icao"="ICAO"];
  .t;
  nwr(area.a)[~"^(amenity|shop|tourism)$"~"."];
  .p;
  rel(bn.p)["route"~"^(bus|trolleybus|tram|train|light_rail|subway)$"];
  rel(bw.p)["route"~"^(bus|trolleybus|tram|train|light_rail|subway)$"];
);
out center tags;
"""

# Country, its official language and EU membership of the airport (wikidata id comes from OSM)
WIKIDATA_QUERY = """
SELECT ?cc ?lang ?langLabel ?eu WHERE {
  wd:QID wdt:P17 ?country .
  ?country wdt:P297 ?cc .
  OPTIONAL { ?country wdt:P37 ?l . ?l wdt:P218 ?lang . }
  BIND(EXISTS { ?country wdt:P463 wd:Q458 } AS ?eu)
  SERVICE wikibase:label { bd:serviceParam wikibase:language "en". ?l rdfs:label ?langLabel . }
}
"""

# Your Europe pages with EU rules for air passengers. index_<lang>.htm exists in every EU language.
EU_PAGES = [
    'https://europa.eu/youreurope/citizens/travel/carry/luggage-restrictions/index_LANG.htm',
    'https://europa.eu/youreurope/citizens/travel/transport-disability/reduced-mobility/index_LANG.htm',
    'https://europa.eu/youreurope/citizens/travel/passenger-rights/air/index_LANG.htm',
]
EU_LICENSE = '© European Union, reuse authorised (Commission Decision 2011/833/EU)'
CHUNK_SIZE = 900   # characters per knowledge document


def fetch_osm(icao: str) -> dict:
    """One Overpass query; if a server is busy, try the next one."""
    query = OVERPASS_QUERY.replace('ICAO', icao)
    for server in OVERPASS_SERVERS:
        try:
            r = requests.post(server, data={'data': query}, headers=HEADERS, timeout=120)
            r.raise_for_status()
            return r.json()   # busy servers answer with text, not JSON -> ValueError
        except (requests.RequestException, ValueError) as error:
            print(f'  {server}: {error}')
    raise SystemExit('All Overpass servers failed. Try again in a minute.')


def make_profile(icao: str, osm: dict) -> dict:
    """What the app needs to know about the airport, all from open data."""
    aerodromes = [e for e in osm['elements'] if e['tags'].get('aeroway') == 'aerodrome']
    if not aerodromes:
        raise SystemExit(f'{icao} not found in OpenStreetMap')
    place = aerodromes[0]
    tags = place['tags']
    center = place.get('center') or place   # ways have 'center', nodes have lat/lon themselves
    profile = {
        'icao': icao,
        'iata': tags.get('iata', ''),
        'name': tags.get('name:en') or tags.get('name', icao),
        'local_name': tags.get('name', ''),
        'phone': tags.get('phone', ''),
        'website': tags.get('website', ''),
        'lat': center['lat'],
        'lon': center['lon'],
        'osm_url': f"https://www.openstreetmap.org/{place['type']}/{place['id']}",
    }

    # Time zone: Open-Meteo finds it from the coordinates
    r = requests.get('https://api.open-meteo.com/v1/forecast', timeout=30, params={
        'latitude': profile['lat'], 'longitude': profile['lon'], 'timezone': 'auto',
        'current': 'temperature_2m'})
    r.raise_for_status()
    profile['tz'] = r.json()['timezone']

    # Country and local language: Wikidata
    profile.update({'country': '', 'lang': '', 'lang_name': '', 'eu': False})
    if tags.get('wikidata'):
        r = requests.get('https://query.wikidata.org/sparql', headers=HEADERS, timeout=60, params={
            'format': 'json', 'query': WIKIDATA_QUERY.replace('QID', tags['wikidata'])})
        r.raise_for_status()
        rows = r.json()['results']['bindings']
        if rows:
            row = rows[0]   # several official languages -> the first one
            profile['country'] = row['cc']['value']
            profile['lang'] = row.get('lang', {}).get('value', '')
            profile['lang_name'] = row.get('langLabel', {}).get('value', '')
            profile['eu'] = row['eu']['value'] == 'true'
    return profile


def _clean_inline(fragment: str) -> str:
    """Strip tags and collapse whitespace inside a single table cell or caption."""
    text = html.unescape(re.sub(r'<[^>]+>', ' ', fragment))
    return re.sub(r'[ \t\r\n\xa0]+', ' ', text).strip()


def _format_table(match: re.Match) -> str:
    """Convert an HTML <table> into compact 'col1 | col2 | ...' lines."""
    table_html = match.group(0)
    rows = []
    cap = re.search(r'(?is)<caption[^>]*>(.*?)</caption>', table_html)
    if cap:
        cap_text = _clean_inline(cap.group(1))
        if cap_text:
            rows.append(cap_text)
    for tr in re.findall(r'(?is)<tr[^>]*>(.*?)</tr>', table_html):
        cells = [_clean_inline(c) for c in re.findall(r'(?is)<t[hd][^>]*>(.*?)</t[hd]>', tr)]
        cells = [c for c in cells if c]
        if cells:
            rows.append(' | '.join(cells))
    return '\n' + '\n'.join(rows) + '\n' if rows else ' '


def page_text(raw_html: str) -> tuple[str, str]:
    """Your Europe page -> (title, article text without menus/share footer, tables intact)."""
    title = re.search(r'<title>([^<]*)', raw_html).group(1).split(' - ')[0].strip()
    match = re.search(r'(?s)<main[^>]*>(.*?)</main>', raw_html)
    body = match.group(1) if match else raw_html
    body = re.sub(r'(?is)<(script|style|nav|button|form|footer)[^>]*>.*?</\1>', ' ', body)
    body = re.sub(r'(?is)<div[^>]*id="share-page"[^>]*>.*$', ' ', body)
    body = re.sub(r'(?is)<table[^>]*>.*?</table>', _format_table, body)
    body = re.sub(r'(?i)</(p|li|h[1-6]|tr|div)>', '\n', body)   # block ends -> new lines
    text = html.unescape(re.sub(r'<[^>]+>', ' ', body))
    lines = []
    for line in text.split('\n'):
        line = re.sub(r'[ \t\xa0]+', ' ', line).strip()
        if len(line) > 2:
            lines.append(line)
    return html.unescape(title), '\n'.join(lines)


def chunks(text: str) -> list[str]:
    """Split text into ~CHUNK_SIZE pieces without splitting pipe-formatted tables."""
    lines = text.split('\n')
    blocks: list[str] = []
    i = 0
    while i < len(lines):
        if ' | ' in lines[i]:
            table_lines = []
            if blocks and ' | ' not in blocks[-1] and len(blocks[-1]) < 140:
                table_lines.append(blocks.pop())
            while i < len(lines) and ' | ' in lines[i]:
                table_lines.append(lines[i])
                i += 1
            blocks.append('\n'.join(table_lines))
        else:
            blocks.append(lines[i])
            i += 1

    pieces, current = [], ''
    for block in blocks:
        if current and len(current) + len(block) > CHUNK_SIZE:
            if len(current.strip()) >= 40:
                pieces.append(current.strip())
            current = ''
        current += block + '\n'
    if len(current.strip()) >= 40:
        pieces.append(current.strip())
    return pieces


def eu_rule_docs(lang: str) -> list[dict]:
    """EU rules from Your Europe in English and the local language -> knowledge documents."""
    docs = []
    today = date.today().isoformat()
    languages = ['en'] + ([lang] if lang and lang != 'en' else [])
    for template in EU_PAGES:
        for language in languages:
            url = template.replace('LANG', language)
            r = requests.get(url, headers=HEADERS, timeout=60)
            r.raise_for_status()
            title, text = page_text(r.text)
            slug = url.split('/')[-2]   # e.g. 'luggage-restrictions'
            for n, piece in enumerate(chunks(text)):
                docs.append({
                    'id': f'eu-{slug}-{language}-{n}',
                    'category': 'rule',
                    'title': f'{title} (Your Europe, EU rules)',
                    'text': piece.strip(),
                    'url': url,
                    'updated': today,
                    'license': EU_LICENSE,
                    'lang': language,
                })
            print(f'  {url}: {len(text)} characters')
    return docs


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit('Usage: python scripts/build_airport.py <ICAO>, e.g. LZKZ')
    icao = sys.argv[1].upper()
    out = Path('data') / icao
    (out / 'docs').mkdir(parents=True, exist_ok=True)

    print('OpenStreetMap...')
    osm = fetch_osm(icao)
    with open(out / 'osm.json', 'w', encoding='utf-8') as f:
        json.dump(osm, f, ensure_ascii=False, indent=1)
    print(f"  {len(osm['elements'])} objects, OSM data from {osm['osm3s']['timestamp_osm_base']}")

    print('Profile (OSM + Open-Meteo + Wikidata)...')
    profile = make_profile(icao, osm)
    with open(out / 'profile.json', 'w', encoding='utf-8') as f:
        json.dump(profile, f, ensure_ascii=False, indent=1)
    print(f'  {profile}')

    if profile['eu']:
        print('EU rules (Your Europe)...')
        docs = eu_rule_docs(profile['lang'])
        with open(out / 'docs' / 'eu_rules.jsonl', 'w', encoding='utf-8') as f:
            for doc in docs:
                f.write(json.dumps(doc, ensure_ascii=False) + '\n')
        print(f'  {len(docs)} documents')
    else:
        print('Not an EU country: no EU rules (the assistant will say it does not know).')

    print(f'Done. Next: AIRPORT_ICAO={icao} python -m app.knowledge')


if __name__ == '__main__':
    main()
