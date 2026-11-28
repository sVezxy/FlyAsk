"""Database rules -> data/<ICAO>/docs/curated_rules.jsonl (the agent's knowledge format).

Written for every airport in the database that has agent data (data/<ICAO>/profile.json,
made by scripts/build_airport.py). The agent code is not touched: app/knowledge.py reads every
data/<ICAO>/docs/*.jsonl and app/tools.py `airport_rules` searches category "rule".
Each document keeps the exact page URL, so the agent's answer links to it.

Usage:  python -m scripts.export_docs     then:  python -m app.knowledge
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, ".")

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session, joinedload  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.models import Airport, Rule  # noqa: E402

DATA_DIR = Path("data")
FILE_NAME = "curated_rules.jsonl"
_VERDICT = {"allowed": "Allowed.", "forbidden": "Not allowed.", "declare": "Must be declared.",
            "limited": "Allowed within limits."}


def _applies(rule: Rule, airport: Airport) -> bool:
    """EU -> every airport, country -> airports of that country, airport -> itself."""
    if rule.scope == "airport":
        return rule.airport_iata == airport.iata
    if rule.scope == "country":
        return rule.country_code == airport.country_code
    return True


def _doc(rule: Rule) -> dict:
    verdict = f" {_VERDICT[rule.verdict]}" if rule.verdict else ""
    return {
        "id": rule.key,  # same scheme as eu_rules.jsonl ("eu-..."), unique: checked on export
        # the agent's airport_rules tool searches "rule"; passenger rights are rules for it too
        "category": "rule",
        "title": rule.title,
        "text": f"{verdict.strip()} {rule.text}".strip(),
        "url": rule.source.url,
        "updated": rule.source.checked_at.isoformat(),
        "license": rule.source.license or "see source",
        "lang": "en",
    }


def _other_ids(docs_dir: Path) -> set[str]:
    """Ids in the other *.jsonl files of the folder (e.g. eu_rules.jsonl from build_airport.py)."""
    ids = set()
    for p in docs_dir.glob("*.jsonl"):
        if p.name != FILE_NAME:
            ids.update(json.loads(line)["id"] for line in p.read_text(encoding="utf-8").splitlines() if line.strip())
    return ids


def export_rules(db: Session, data_dir: Path = DATA_DIR) -> str:
    rules = list(db.scalars(select(Rule).options(joinedload(Rule.source)).order_by(Rule.key)))
    written = []
    for airport in db.scalars(select(Airport).order_by(Airport.iata)):
        airport_dir = Path(data_dir) / airport.icao
        if not (airport_dir / "profile.json").is_file():
            continue  # no agent data for this airport yet (scripts/build_airport.py <ICAO>)
        docs = [_doc(r) for r in rules if _applies(r, airport)]
        path = airport_dir / "docs" / FILE_NAME
        clash = {d["id"] for d in docs} & _other_ids(path.parent)
        if clash:
            raise ValueError(f"{airport.icao}: ids already used by other docs files: {sorted(clash)}")
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            for doc in docs:
                f.write(json.dumps(doc, ensure_ascii=False) + "\n")
        written.append(f"{path} ({len(docs)})")
    return ", ".join(written) or "no airport has data/<ICAO>/profile.json"


if __name__ == "__main__":
    with SessionLocal() as session:
        print(export_rules(session))
