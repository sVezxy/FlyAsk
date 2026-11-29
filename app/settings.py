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

# English, Ukrainian (the site's language) + the local languages of the airports the site shows
# (the site offers the airport country's language as a third option: SK, DE, PL)
LANGUAGES = {'en': 'English', 'uk': 'Ukrainian', 'sk': 'Slovak', 'de': 'German', 'pl': 'Polish'}
if AIRPORT.get('lang'):
    LANGUAGES[AIRPORT['lang']] = AIRPORT['lang_name']

# --- Knowledge search ---
TOP_K = 4
MAX_DISTANCE = float(os.getenv('MAX_DISTANCE', '1.2'))

# --- Fixed texts (returned when no verified source exists or API fails) ---
FALLBACK = {
    'en': "I can't confirm this from verified sources. "
          'Please ask the airport information desk or check the airport website.',
    'uk': 'Не можу підтвердити це з перевірених джерел. '
          'Зверніться, будь ласка, до інформаційної стійки аеропорту або перегляньте сайт аеропорту.',
    'sk': 'Túto informáciu nemôžem potvrdiť z overených zdrojov. '
          'Obráťte sa, prosím, na informačné centrum letiska alebo navštívte web letiska.',
    'de': 'Ich kann diese Information nicht aus verifizierten Quellen bestätigen. '
          'Bitte wenden Sie sich an den Informationsschalter oder besuchen Sie die Website des Flughafens.',
    'pl': 'Nie mogę potwierdzić tej informacji w zweryfikowanych źródłach. '
          'Prosimy zwrócić się do punktu informacyjnego lotniska lub sprawdzić stronę internetową lotniska.',
}
UNAVAILABLE = {
    'en': 'The assistant is temporarily unavailable. Please ask the airport information desk.',
    'uk': 'Помічник тимчасово недоступний. Зверніться, будь ласка, до інформаційної стійки аеропорту.',
    'sk': 'Asistent je dočasne nedostupný. Obráťte sa, prosím, na informačné centrum letiska.',
    'de': 'Der Assistent ist vorübergehend nicht verfügbar. Bitte wenden Sie sich an den Informationsschalter.',
    'pl': 'Asystent jest chwilowo niedostępny. Prosimy zwrócić się do punktu informacyjnego lotniska.',
}

# Without a phone number: for airports other than AIRPORT_ICAO (we only know this one's phone).
FALLBACK_PLAIN = dict(FALLBACK)
UNAVAILABLE_PLAIN = dict(UNAVAILABLE)

if AIRPORT.get('phone'):
    phone = AIRPORT['phone']
    for table in (FALLBACK, UNAVAILABLE):
        table['en'] += f' Airport phone: {phone}.'
        table['uk'] += f' Телефон аеропорту: {phone}.'
        table['sk'] += f' Telefón letiska: {phone}.'
        table['de'] += f' Flughafentelefon: {phone}.'
        table['pl'] += f' Telefon lotniska: {phone}.'


def text(table: dict[str, str], lang: str) -> str:
    """Return fixed text in the passenger's language, falling back to English."""
    return table.get(lang, table['en'])
