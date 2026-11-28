"""Import OpenStreetMap services into the database now (the server also does it daily).

Usage:
    python -m scripts.import_osm            # all airports from the airports table
    python -m scripts.import_osm KSC VIE    # only these
"""
import logging
import sys

sys.path.insert(0, ".")

from app.service.scheduler import sync_due_airports  # noqa: E402


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    results = sync_due_airports(force=True, only=sys.argv[1:] or None)
    if not results:
        print("No airports found. Run first: python -m scripts.seed")
    for r in results:
        print(r)


if __name__ == "__main__":
    main()
