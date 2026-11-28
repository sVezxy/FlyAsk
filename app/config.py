"""All settings in one place. Values come from .env."""
import os

from dotenv import load_dotenv

load_dotenv()

# Local OpenAI-compatible API (Perun / TUKE)
LLM_BASE_URL = os.getenv('LLM_BASE_URL', '')   # e.g. https://<host>/v1
LLM_API_KEY = os.getenv('LLM_API_KEY', '')
LLM_MODEL = os.getenv('LLM_MODEL', 'gpt-oss-120b')
EMBED_MODEL = os.getenv('EMBED_MODEL', 'bge-m3')

DOCS_DIR = 'data/docs'          # every *.jsonl here is loaded (one file per source)
TRANSPORT_PATH = 'data/transport.json'
INDEX_DIR = 'index'

TOP_K = 4
# Vectors are normalized, so FAISS distance is in [0, 4]: smaller = closer.
# Calibrate on real questions!
MAX_DISTANCE = float(os.getenv('MAX_DISTANCE', '1.0'))

# One airport for now. To add more later: more entries + an `airport` field in docs.
AIRPORT = {'name': 'Košice Airport', 'iata': 'KSC', 'icao': 'LZKZ', 'tz': 'Europe/Bratislava'}
AIRPORT_ICAO = AIRPORT['icao']
AIRPORT_TZ = AIRPORT['tz']
LANGUAGES = {'en': 'English', 'sk': 'Slovak'}
