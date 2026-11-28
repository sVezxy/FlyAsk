"""Knowledge documents and the source registry.

Documents live in data/docs/*.jsonl, one file per data source (osm.jsonl, eu_rules.jsonl, ...),
so team members never edit the same file. Sources shown to the user are ALWAYS built
from this registry, never from text written by the model.

Document fields:
  required: id, category, title, text, url, updated, license
  optional: airport (default KSC), lang, valid_from / valid_to (rule versions, Level 4)
"""
import json
from functools import lru_cache
from pathlib import Path

from app.config import DOCS_DIR

REQUIRED = ('id', 'category', 'title', 'text', 'url', 'updated', 'license')
CATEGORIES = {'service', 'rule', 'transport', 'airport', 'passenger_rights'}


def load_docs(docs_dir: str = DOCS_DIR) -> list[dict]:
    """Read every *.jsonl in docs_dir and validate it. Fails loudly on bad data."""
    docs: list[dict] = []
    for path in sorted(Path(docs_dir).glob('*.jsonl')):
        with open(path, encoding='utf-8') as f:
            for n, line in enumerate(f, start=1):
                if not line.strip():
                    continue
                doc = json.loads(line)
                missing = [k for k in REQUIRED if not doc.get(k)]
                if missing:
                    raise ValueError(f'{path.name}:{n} missing fields {missing}')
                if doc['category'] not in CATEGORIES:
                    raise ValueError(f"{path.name}:{n} unknown category {doc['category']!r}")
                docs.append(doc)

    ids = [d['id'] for d in docs]
    duplicates = {i for i in ids if ids.count(i) > 1}
    if duplicates:
        raise ValueError(f'duplicate ids: {sorted(duplicates)}')
    return docs


@lru_cache
def registry() -> dict[str, dict]:
    """id -> {title, url, updated}. Cached: restart the server after changing data."""
    from app.tools import TOOL_SOURCES  # imported here to avoid a circular import

    docs = {
        d['id']: {'title': d['title'], 'url': d['url'], 'updated': d.get('updated')}
        for d in load_docs()
    }
    return {**docs, **TOOL_SOURCES}
