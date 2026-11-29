"""Offline unit tests for app/osm.py (no network calls).

Usage: python eval/test_osm.py
"""

import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import requests

sys.path.insert(0, ".")
from app import osm  # noqa: E402


SAMPLE_OSM = {
    "elements": [
        {"type": "node", "id": 1, "tags": {"amenity": "cafe", "name": "Juice Factory"}},
        {"type": "way", "id": 2, "tags": {"amenity": "cafe", "name": "Juice Factory", "opening_hours": "05:00-22:00"}},
        {"type": "node", "id": 3, "tags": {"amenity": "restaurant", "name": "Alpha Bistro"}},
        {"type": "node", "id": 4, "tags": {"amenity": "cafe"}},
        {"type": "node", "id": 5, "tags": {"amenity": "pharmacy", "name": "Flughafen Apotheke", "opening_hours": "07:00-19:00"}},
        {"type": "node", "id": 6, "tags": {"shop": "supermarket", "name": "Billa", "opening_hours": "07:00-19:00"}},
        {"type": "node", "id": 7, "tags": {"shop": "vacant", "name": "Old Shop"}},
        {"type": "node", "id": 8, "tags": {"amenity": "atm", "operator": "Raiffeisen", "opening_hours": "24/7"}},
        {"type": "way", "id": 9, "tags": {"amenity": "parking", "name": "P2", "charge": "€3/hour", "opening_hours": "24/7"}},
        {"type": "way", "id": 10, "tags": {"amenity": "parking", "name": "Mazur", "fee": "yes"}},
        {"type": "way", "id": 11, "tags": {"amenity": "parking", "name": "Staff", "access": "private"}},
        {"type": "node", "id": 12, "tags": {"amenity": "parking_entrance"}},
        {"type": "node", "id": 20, "tags": {"highway": "bus_stop", "name": "Flughafen Wien Busterminal"}},
        {"type": "way", "id": 21, "tags": {"railway": "platform", "name": "Flughafen Wien"}},
        {"type": "relation", "id": 29, "tags": {"type": "route", "route": "bus", "ref": "VAB2", "network": "VAB", "from": "Schwedenplatz", "to": "Airport"}},
        {"type": "relation", "id": 30, "tags": {"type": "route", "route": "bus", "ref": "VAB2", "network": "VAB", "from": "Airport", "to": "Schwedenplatz"}},
        {"type": "relation", "id": 31, "tags": {"type": "route", "route": "bus", "ref": "VAB2"}},
        {"type": "relation", "id": 32, "tags": {"type": "route", "route": "bus", "ref": "N66", "network": "Flixbus", "service": "long_distance", "from": "Flughafen Wien", "to": "Hamburg ZOB"}},
        {"type": "relation", "id": 33, "tags": {"type": "route", "route": "bus", "ref": "102807", "operator": "Slovak Lines Express", "from": "Flughafen Wien", "to": "Bratislava"}},
        {"type": "relation", "id": 34, "tags": {"type": "route", "route": "bus", "ref": "as", "from": "Flughafen Wien Busterminal", "to": "Flughafen Wien Mazur Parkplatz"}},
    ]
}


class FakeResponse:
    def __init__(self, status_code: int = 200, payload=None) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class TestOsm(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp.name)
        (self.data_dir / "LOWW").mkdir()
        (self.data_dir / "LOWW" / "osm.json").write_text(json.dumps(SAMPLE_OSM), encoding="utf-8")

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_services_categories_noise_and_dedup(self) -> None:
        food = osm.get_services("loww", "food_and_drinks", data_dir=self.data_dir)
        self.assertEqual(food["icao"], "LOWW")
        self.assertEqual([i["name"] for i in food["items"]], ["Juice Factory", "Alpha Bistro"])
        self.assertEqual(food["items"][0]["opening_hours"], "05:00-22:00")
        self.assertEqual(food["items"][0]["source_url"], "https://www.openstreetmap.org/way/2")
        self.assertIsNone(food["items"][1]["opening_hours"])

        self.assertEqual([i["name"] for i in osm.get_services("LOWW", "shops", data_dir=self.data_dir)["items"]], ["Billa"])
        self.assertEqual([i["name"] for i in osm.get_services("LOWW", "pharmacy", data_dir=self.data_dir)["items"]], ["Flughafen Apotheke"])
        self.assertEqual([i["name"] for i in osm.get_services("LOWW", "cash", data_dir=self.data_dir)["items"]], ["Raiffeisen"])

        parking = osm.get_services("LOWW", "parking_and_cars", data_dir=self.data_dir)
        self.assertEqual([i["name"] for i in parking["items"]], ["P2", "Mazur"])
        self.assertEqual(parking["items"][0]["details"], "€3/hour")
        self.assertEqual(parking["items"][1]["details"], "fee: yes")

    def test_transport_stops_and_route_dedup(self) -> None:
        tr = osm.get_transport("LOWW", data_dir=self.data_dir)
        self.assertEqual([(s["kind"], s["name"]) for s in tr["stops"]], [
            ("bus", "Flughafen Wien Busterminal"),
            ("train", "Flughafen Wien"),
        ])
        # Intercity coaches (Flixbus, Slovak Lines) and airport parking shuttles are excluded,
        # and outbound direction (Airport -> Schwedenplatz) is preferred over inbound.
        self.assertEqual(len(tr["routes"]), 1)
        self.assertEqual(tr["routes"][0]["ref"], "VAB2")
        self.assertEqual(tr["routes"][0]["network"], "VAB")
        self.assertEqual(tr["routes"][0]["from"], "Airport")
        self.assertEqual(tr["routes"][0]["to"], "Schwedenplatz")
        self.assertEqual(tr["routes"][0]["source_url"], "https://www.openstreetmap.org/relation/30")

    @patch("app.osm.requests.post")
    def test_disk_cache_and_dynamic_fetch(self, mock_post) -> None:
        self.assertIsNotNone(osm.get_services("LOWW", "pharmacy", data_dir=self.data_dir))
        mock_post.assert_not_called()

        # First mirror fails (502), second mirror succeeds
        mock_post.side_effect = [FakeResponse(502, None), FakeResponse(200, SAMPLE_OSM)]

        res = osm.get_services("LKPR", "pharmacy", data_dir=self.data_dir)
        self.assertEqual(res["total_found"], 1)
        self.assertEqual(mock_post.call_count, 2)
        self.assertTrue((self.data_dir / "LKPR" / "osm.json").is_file())

    @patch("app.osm.requests.post")
    def test_invalid_inputs_and_network_error_return_none(self, mock_post) -> None:
        for bad in ("", "VIE", "LOWW?x=1", None):
            self.assertIsNone(osm.get_services(bad, "pharmacy", data_dir=self.data_dir))
        self.assertIsNone(osm.get_services("LOWW", "unknown", data_dir=self.data_dir))
        mock_post.assert_not_called()

        mock_post.side_effect = requests.Timeout("timed out")
        self.assertIsNone(osm.get_services("EDDM", "pharmacy", data_dir=self.data_dir))


if __name__ == "__main__":
    unittest.main()
