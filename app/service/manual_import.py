"""data/manual/records.csv -> database (rules + their sources).

The CSV is the single source of truth for manual rules: re-import updates rows by `id`,
and rules whose id is no longer in the CSV are deleted. OSM data is never touched.
"""
import csv
import logging
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Rule, Source
from app.models.rule import RULE_KINDS, RULE_SCOPES, RULE_VERDICTS

log = logging.getLogger(__name__)

CSV_PATH = Path("data/manual/records.csv")
REQUIRED = ("id", "type", "scope", "category", "title", "text", "url", "source_title", "checked_at")
_RULE_FIELDS = ("kind", "scope", "country_code", "airport_iata", "category", "title", "text", "verdict")


def read_records(path: Path | str = CSV_PATH) -> list[dict]:
    """Read and validate the CSV. Raises ValueError listing every bad line."""
    with open(path, encoding="utf-8", newline="") as f:
        rows = [{k: (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]

    errors, seen = [], set()
    for n, r in enumerate(rows, start=2):  # line 1 is the header
        missing = [k for k in REQUIRED if not r.get(k)]
        if missing:
            errors.append(f"line {n}: missing {missing}")
            continue
        if r["id"] in seen:
            errors.append(f"line {n}: duplicate id {r['id']!r}")
        seen.add(r["id"])
        if r["type"] not in RULE_KINDS:
            errors.append(f"line {n}: type {r['type']!r} not supported yet (use {RULE_KINDS})")
        if r["scope"] not in RULE_SCOPES:
            errors.append(f"line {n}: scope must be one of {RULE_SCOPES}")
        if r["scope"] == "country" and not r.get("country"):
            errors.append(f"line {n}: scope=country needs `country`")
        if r["scope"] == "airport" and not r.get("airport"):
            errors.append(f"line {n}: scope=airport needs `airport`")
        if r.get("verdict") and r["verdict"] not in RULE_VERDICTS:
            errors.append(f"line {n}: verdict must be empty or one of {RULE_VERDICTS}")
        if not r["url"].startswith(("http://", "https://")):
            errors.append(f"line {n}: url must start with http(s)://")
        try:
            date.fromisoformat(r["checked_at"])
        except ValueError:
            errors.append(f"line {n}: checked_at must be YYYY-MM-DD")
    if errors:
        raise ValueError("records.csv has errors:\n  " + "\n  ".join(errors))
    return rows


def _rule_values(r: dict) -> dict:
    scope = r["scope"]
    return {
        "kind": r["type"],
        "scope": scope,
        "country_code": r["country"].upper() if scope == "country" else None,
        "airport_iata": r["airport"].upper() if scope == "airport" else None,
        "category": r["category"],
        "title": r["title"],
        "text": r["text"],
        "verdict": r.get("verdict") or None,
    }


def import_records(db: Session, rows: list[dict]) -> dict:
    """Upsert sources and rules from validated CSV rows. Returns counters."""
    stats = {"added": 0, "updated": 0, "unchanged": 0, "removed": 0, "sources": 0}
    sources = {s.url: s for s in db.scalars(select(Source))}
    rules = {r.key: r for r in db.scalars(select(Rule))}
    try:
        for r in rows:
            src = sources.get(r["url"])
            if src is None:
                src = sources[r["url"]] = Source(url=r["url"], title="", checked_at=date.today())
                db.add(src)
                stats["sources"] += 1
            src.title = r["source_title"]
            src.license = r.get("license") or None
            src.checked_at = date.fromisoformat(r["checked_at"])

            values = _rule_values(r)
            rule = rules.get(r["id"])
            if rule is None:
                db.add(Rule(key=r["id"], source=src, **values))
                stats["added"] += 1
            elif rule.source is not src or any(getattr(rule, k) != v for k, v in values.items()):
                for k, v in values.items():
                    setattr(rule, k, v)
                rule.source = src
                stats["updated"] += 1
            else:
                stats["unchanged"] += 1

        keep = {r["id"] for r in rows}
        for key, rule in rules.items():
            if key not in keep:
                db.delete(rule)
                stats["removed"] += 1
        db.commit()
    except Exception:
        db.rollback()
        raise
    log.info("manual import: %s", stats)
    return stats
