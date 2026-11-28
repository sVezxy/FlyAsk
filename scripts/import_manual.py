"""Import data/manual/records.csv into the database, then refresh the agent's rules file.

Usage:  python -m scripts.import_manual
Then (so the agent sees the change):  python -m app.knowledge
"""
import sys

sys.path.insert(0, ".")

from app.core.database import SessionLocal  # noqa: E402
from app.service.manual_import import import_records, read_records  # noqa: E402
from scripts.export_docs import export_rules  # noqa: E402


def main() -> None:
    try:
        rows = read_records()
    except ValueError as e:
        sys.exit(str(e))
    with SessionLocal() as db:
        print("rules:", import_records(db, rows))
        print("agent file:", export_rules(db))
    print("Next: python -m app.knowledge  (rebuild the agent's search index)")


if __name__ == "__main__":
    main()
