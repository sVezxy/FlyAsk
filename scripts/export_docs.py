"""Database -> data/docs/rules.jsonl in the agent's document format (see README "Knowledge data").

The agent code is not touched: it already reads every data/docs/*.jsonl.
Each document keeps the exact page URL, so the agent's answer links to it.

Usage:  python -m scripts.export_docs
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, ".")

from sqlalchemy import select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.models import Airport, Rule  # noqa: E402

RULES_FILE = Path("data/docs/rules.jsonl")
_VERDICT = {"allowed": "Allowed.", "forbidden": "Not allowed.", "declare": "Must be declared.",
            "limited": "Allowed within limits."}


def _airports_for(rule: Rule, airports: list[Airport]) -> list[str]:
    """Which airports a rule applies to: EU -> all, country -> its airports, airport -> itself."""
    if rule.scope == "airport":
        return [rule.airport_iata]
    if rule.scope == "country":
        return [a.iata for a in airports if a.country_code == rule.country_code]
    return [a.iata for a in airports]


def export_rules(db: Session, path: Path = RULES_FILE) -> str:
    airports = list(db.scalars(select(Airport)))
    lines = []
    for rule in db.scalars(select(Rule).order_by(Rule.key)):
        verdict = f" {_VERDICT[rule.verdict]}" if rule.verdict else ""
        for iata in _airports_for(rule, airports):
            lines.append({
                "id": f"{rule.key}-{iata.lower()}",
                "category": "passenger_rights" if rule.kind == "passenger_right" else "rule",
                "airport": iata,
                "title": rule.title,
                "text": f"{rule.title}.{verdict} {rule.text}",
                "url": rule.source.url,
                "updated": rule.source.checked_at.isoformat(),
                "license": rule.source.license or "see source",
                "lang": "en",
            })
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for doc in lines:
            f.write(json.dumps(doc, ensure_ascii=False) + "\n")
    return f"{path} ({len(lines)} documents)"


if __name__ == "__main__":
    with SessionLocal() as session:
        print(export_rules(session))
