"""Settings (from .env), the airport profile, and fixed texts shown to passengers."""
import json
import os

from dotenv import load_dotenv

load_dotenv()

# --- OpenAI-compatible API (Perun) ---
LLM_BASE_URL = os.getenv('LLM_BASE_URL', '')
LLM_API_KEY = os.getenv('LLM_API_KEY', '')
LLM_MODEL = os.getenv('LLM_MODEL', 'gpt-oss-120b')
EMBED_MODEL = os.getenv('EMBED_MODEL', 'bge-m3')

# --- Airport: chosen by ICAO code (e.g. LZKZ, LOWW) ---
AIRPORT_ICAO = os.getenv('AIRPORT_ICAO', 'LZKZ').upper()

DATA_DIR = f'data/{AIRPORT_ICAO}'
DOCS_DIR = f'{DATA_DIR}/docs'
INDEX_DIR = f'index/{AIRPORT_ICAO}'

try:
    with open(f'{DATA_DIR}/profile.json', encoding='utf-8') as f:
        AIRPORT = json.load(f)
except FileNotFoundError:
    raise SystemExit(f'No data for {AIRPORT_ICAO}. Run: python scripts/build_airport.py {AIRPORT_ICAO}')

# Supported languages (EN + SK/DE/PL, plus any other airport local language)
LANGUAGES = {
    'en': 'English',
    'sk': 'Slovak',
    'de': 'German',
    'pl': 'Polish',
}
if AIRPORT.get('lang') and AIRPORT['lang'] not in LANGUAGES:
    LANGUAGES[AIRPORT['lang']] = AIRPORT['lang_name']

# --- Knowledge search ---
TOP_K = 4
MAX_DISTANCE = float(os.getenv('MAX_DISTANCE', '1.2'))

# --- Fixed texts (returned when no verified source exists or API fails) ---
FALLBACK = {
    'en': "I can't confirm this from verified sources. "
          'Please ask the airport information desk or check the airport website.',
    'sk': 'Túto informáciu nemôžem potvrdiť z overených zdrojov. '
          'Obráťte sa, prosím, na informačné centrum letiska alebo navštívte web letiska.',
    'de': 'Ich kann diese Information nicht aus verifizierten Quellen bestätigen. '
          'Bitte wenden Sie sich an den Informationsschalter oder besuchen Sie die Website des Flughafens.',
    'pl': 'Nie mogę potwierdzić tej informacji w zweryfikowanych źródłach. '
          'Proszę skontaktować się z punktem informacji lotniskowej lub sprawdzić stronę internetową lotniska.',
}
UNAVAILABLE = {
    'en': 'The assistant is temporarily unavailable. Please ask the airport information desk.',
    'sk': 'Asistent je dočasne nedostupný. Obráťte sa, prosím, na informačné centrum letiska.',
    'de': 'Der Assistent ist vorübergehend nicht verfügbar. Bitte wenden Sie sich an den Informationsschalter.',
    'pl': 'Asystent jest chwilowo niedostępny. Proszę skontaktować się z punktem informacji lotniskowej.',
}

# Shown when the model called no tool: greeting, off-topic question, or prompt injection
CAPABILITIES = {
    'en': f"Hello! I'm the passenger assistant of {AIRPORT['name']}. I can help with flights "
          '(departures, arrivals, live status, gate), cafes, shops, ATMs, parking and taxis, '
          'public transport to the city, weather, and EU passenger rules (hand luggage, assistance, '
          'cancelled flights). For example: "Where can I get a coffee?"',
    'sk': f"Dobrý deň! Som asistent pre cestujúcich – {AIRPORT['name']}. Pomôžem s letmi "
          '(odlety, prílety, aktuálny stav, gate), kaviarňami, obchodmi, bankomatmi, parkovaním '
          'a taxíkmi, verejnou dopravou do mesta, počasím a pravidlami EÚ pre cestujúcich (príručná '
          'batožina, asistencia, zrušené lety). Napríklad: „Kde si môžem dať kávu?“',
    'de': f"Hallo! Ich bin der Passagierassistent – {AIRPORT['name']}. Ich helfe bei Flügen "
          '(Abflüge, Ankünfte, Live-Status, Gate), Cafés, Geschäften, Geldautomaten, Parken und '
          'Taxis, öffentlichen Verkehrsmitteln in die Stadt, Wetter und EU-Fluggastrechten (Handgepäck, '
          'Unterstützung, annullierte Flüge). Zum Beispiel: „Wo kann ich einen Kaffee trinken?“',
    'pl': f"Cześć! Jestem asystentem pasażerów – {AIRPORT['name']}. Pomogę z lotami "
          '(odloty, przyloty, aktualny status, gate), kawiarniami, sklepami, bankomatami, parkingiem '
          'i taksówkami, transportem publicznym do miasta, pogodą oraz prawami pasażerów UE (bagaż '
          'podręczny, asysta, odwołane loty). Na przykład: „Gdzie mogę się napić kawy?”',
}

if AIRPORT.get('phone'):
    phone = AIRPORT['phone']
    for table in (FALLBACK, UNAVAILABLE):
        table['en'] += f' Airport phone: {phone}.'
        table['sk'] += f' Telefón letiska: {phone}.'
        table['de'] += f' Flughafentelefon: {phone}.'
        table['pl'] += f' Telefon lotniska: {phone}.'


def text(table: dict[str, str], lang: str) -> str:
    """Return fixed text in the passenger's language, falling back to English."""
    return table.get(lang, table['en'])
