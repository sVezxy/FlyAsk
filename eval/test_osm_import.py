"""Offline tests for OSM -> services sync (SQLite in memory, no network).

Usage:
    python eval/test_osm_import.py
    python -m unittest eval/test_osm_import.py
"""
import sys
import unittest
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

sys.path.insert(0, ".")
from app.models import Airport, Base, Country, Service, Source  # noqa: E402
from app import osm  # noqa: E402
from app.service import osm_import  # noqa: E402


def place(osm_id, name, category="cash", hours=None, kind="node"):
    return {"name": name, "subtype": "atm", "opening_hours": hours, "details": None,
            "category": category, "osm_type": kind, "osm_id": osm_id,
            "source_url": f"https://www.openstreetmap.org/{kind}/{osm_id}"}


class SyncTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://")
        Base.metadata.create_all(engine)
        self.db = Session(engine)
        self.db.add(Country(code="SK", name="Словаччина", in_eu=True, in_schengen=True, currency="EUR"))
        self.ksc = Airport(iata="KSC", icao="LZKZ", name="Košice", city="Košice",
                           country_code="SK", timezone="Europe/Bratislava")
        self.db.add(self.ksc)
        self.db.commit()

    def tearDown(self):
        self.db.close()

    def services(self):
        return {s.name: s for s in self.db.scalars(select(Service))}

    def test_first_import_adds_rows_with_sources(self):
        stats = osm_import.sync_airport(self.db, self.ksc, [place(1, "ATM"), place(2, "Avis", "parking_and_cars")])
        self.assertEqual((stats["added"], stats["removed"]), (2, 0))
        atm = self.services()["ATM"]
        self.assertEqual(atm.source.url, "https://www.openstreetmap.org/node/1")
        self.assertEqual(atm.source.license, osm_import.OSM_LICENSE)

    def test_reimport_updates_without_duplicates(self):
        osm_import.sync_airport(self.db, self.ksc, [place(1, "ATM")])
        stats = osm_import.sync_airport(self.db, self.ksc, [place(1, "ATM", hours="24/7")])
        self.assertEqual((stats["added"], stats["updated"]), (0, 1))
        self.assertEqual(len(self.services()), 1)
        self.assertEqual(self.services()["ATM"].opening_hours, "24/7")
        self.assertEqual(self.db.query(Source).count(), 1)

    def test_unchanged_is_counted(self):
        osm_import.sync_airport(self.db, self.ksc, [place(1, "ATM")])
        stats = osm_import.sync_airport(self.db, self.ksc, [place(1, "ATM")])
        self.assertEqual((stats["updated"], stats["unchanged"]), (0, 1))

    def test_closed_place_removed_manual_row_kept(self):
        manual_src = Source(title="Airport website", url="https://example.org/wifi", checked_at=date.today())
        self.db.add(Service(airport_iata="KSC", category="wifi", name="Free Wi-Fi", source=manual_src))
        self.db.commit()
        osm_import.sync_airport(self.db, self.ksc, [place(1, "ATM"), place(2, "Cafe")])
        stats = osm_import.sync_airport(self.db, self.ksc, [place(1, "ATM")])
        self.assertEqual(stats["removed"], 1)
        self.assertEqual(set(self.services()), {"ATM", "Free Wi-Fi"})

    def test_overpass_down_keeps_data(self):
        osm_import.sync_airport(self.db, self.ksc, [place(1, "ATM")])
        with patch.object(osm_import, "fetch_places", return_value=None):
            stats = osm_import.sync_airport(self.db, self.ksc)
        self.assertEqual(stats["status"], "failed")
        self.assertEqual(set(self.services()), {"ATM"})

    def test_empty_answer_keeps_data(self):
        osm_import.sync_airport(self.db, self.ksc, [place(1, "ATM")])
        stats = osm_import.sync_airport(self.db, self.ksc, [])
        self.assertEqual(stats["status"], "empty")
        self.assertEqual(set(self.services()), {"ATM"})

    def test_same_element_in_two_categories_once(self):
        osm_import.sync_airport(self.db, self.ksc, [place(1, "X", "cash"), place(1, "X", "shops")])
        self.assertEqual(len(self.services()), 1)

    def test_is_due(self):
        self.assertTrue(osm_import.is_due(self.db, "KSC", 24))  # never synced
        osm_import.sync_airport(self.db, self.ksc, [place(1, "ATM")])
        self.assertFalse(osm_import.is_due(self.db, "KSC", 24))
        later = datetime.now(timezone.utc) + timedelta(hours=25)
        self.assertTrue(osm_import.is_due(self.db, "KSC", 24, now=later))


class FetchTests(unittest.TestCase):
    def test_fetch_parses_osm_ids(self):
        items = {"items": [{"name": "ATM", "subtype": "atm", "opening_hours": "24/7", "details": None,
                            "source_url": "https://www.openstreetmap.org/way/42"}]}
        with patch("app.osm.load_osm", return_value={"elements": []}), \
             patch("app.osm.get_services", side_effect=lambda icao, cat, **kw: items if cat == "cash" else None):
            places = osm_import.fetch_places("LZKZ")
        self.assertEqual([(p["osm_type"], p["osm_id"], p["category"]) for p in places], [("way", 42, "cash")])

    def test_partial_overpass_answer_is_failure(self):
        class Resp:
            status_code = 200

            def json(self):
                return {"elements": [{"type": "node", "id": 1}],
                        "remark": "runtime error: Query timed out"}

        with patch("app.osm.requests.post", return_value=Resp()):
            self.assertIsNone(osm._fetch_osm("LZKZ"))

    def test_fetch_failure(self):
        with patch("app.osm.load_osm", return_value=None):
            self.assertIsNone(osm_import.fetch_places("LZKZ"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
