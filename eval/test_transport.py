"""Offline tests for routes airport -> city centre (no network, SQLite in memory).

Usage:
    python eval/test_transport.py
    python -m unittest eval/test_transport.py
"""
import sys
import unittest
from unittest.mock import patch

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

sys.path.insert(0, ".")
from app import osm  # noqa: E402
from app.models import Airport, Base, Country, TransportRoute  # noqa: E402
from app.service import transport_import  # noqa: E402

# Airport at lat 48.66, city centre ~6 km north. 0.01° lat ≈ 1.1 km.
AP = (48.660, 21.240)


def node(nid, lat, name, lon=21.240):
    return {"type": "node", "id": nid, "lat": lat, "lon": lon, "tags": {"name": name}}


def route(rid, ref, stop_ids, mode="bus", role="platform", **tags):
    return {"type": "relation", "id": rid,
            "tags": {"type": "route", "route": mode, "ref": ref, **tags},
            "members": [{"type": "node", "ref": s, "role": role} for s in stop_ids]}


def osm_answer(*routes):
    return {"elements": [
        {"type": "way", "id": 1, "center": {"lat": AP[0], "lon": AP[1]}, "tags": {"aeroway": "aerodrome"}},
        node(10, 48.661, "Letisko"),                 # at the airport
        node(11, 48.661, "Letisko"),                 # stop_position of the same stop
        node(12, 48.690, "Suburb"),
        node(13, 48.716, "Centre"),                  # ~0.1 km from the city node
        node(14, 48.690, "Far east", lon=21.700),   # ~34 km away, never near the centre
        node(15, 49.700, "Other city"),             # ~115 km: intercity line
        *routes,
        {"type": "node", "id": 99, "lat": 48.717, "lon": 21.240,
         "tags": {"place": "city", "name": "Košice"}},
    ]}


class CityRoutesTests(unittest.TestCase):
    def test_line_to_centre_found_with_exit_stop(self):
        r = osm.city_routes_from_osm(osm_answer(
            route(100, "23", [10, 11, 12, 13], role="forward_stop", to="Centre")))
        self.assertEqual(r["city"], "Košice")
        [line] = r["routes"]
        self.assertEqual((line["ref"], line["exit_stop"], line["to"]), ("23", "Centre", "Centre"))
        self.assertEqual(line["stops"], 2)          # Suburb, Centre (platform+stop_position not doubled)
        self.assertEqual(line["source_url"], "https://www.openstreetmap.org/relation/100")

    def test_direction_towards_airport_skipped(self):
        r = osm.city_routes_from_osm(osm_answer(route(100, "23", [13, 12, 10])))
        self.assertEqual(r["routes"], [])

    def test_line_not_reaching_centre_skipped(self):
        r = osm.city_routes_from_osm(osm_answer(route(100, "7", [10, 14])))
        self.assertEqual(r["routes"], [])

    def test_intercity_and_train_skipped(self):
        r = osm.city_routes_from_osm(osm_answer(
            route(100, "901", [10, 13, 15]),
            route(101, "S7", [10, 12, 13], mode="train")))
        self.assertEqual(r["routes"], [])

    def test_both_directions_of_one_line_once(self):
        r = osm.city_routes_from_osm(osm_answer(
            route(100, "23", [10, 12, 13]), route(101, "23", [13, 12, 10])))
        self.assertEqual([x["ref"] for x in r["routes"]], ["23"])

    def test_airport_missing_is_none(self):
        self.assertIsNone(osm.city_routes_from_osm({"elements": []}))


def result(*refs):
    return {"city": "Košice", "routes": [
        {"mode": "bus", "ref": ref, "name": None, "to": "Centre", "operator": None,
         "exit_stop": "Centre", "exit_km": 0.1, "stops": 3, "duration": None,
         "osm_id": i, "source_url": f"https://www.openstreetmap.org/relation/{i}"}
        for i, ref in enumerate(refs, start=1)]}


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

    def refs(self):
        return sorted(r.ref for r in self.db.scalars(select(TransportRoute)))

    def test_resync_replaces_without_duplicates(self):
        transport_import.sync_transport(self.db, self.ksc, result("23", "24"))
        stats = transport_import.sync_transport(self.db, self.ksc, result("23"))
        self.assertEqual((stats["status"], stats["routes"], stats["was"]), ("ok", 1, 2))
        self.assertEqual(self.refs(), ["23"])
        self.assertIsNotNone(transport_import.last_transport_sync(self.db, "KSC"))

    def test_overpass_down_keeps_routes(self):
        transport_import.sync_transport(self.db, self.ksc, result("23"))
        with patch("app.osm.get_city_routes", return_value=None):
            stats = transport_import.sync_transport(self.db, self.ksc)
        self.assertEqual(stats["status"], "failed")
        self.assertEqual(self.refs(), ["23"])

    def test_empty_answer_keeps_routes(self):
        transport_import.sync_transport(self.db, self.ksc, result("23"))
        stats = transport_import.sync_transport(self.db, self.ksc, result())
        self.assertEqual(stats["status"], "empty")
        self.assertEqual(self.refs(), ["23"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
