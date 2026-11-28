"""Offline tests for /api/v1 airport & flight endpoints (avionio is mocked).

Usage:
    python eval/test_flights_api.py
    python -m unittest eval/test_flights_api.py
"""

import sys
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, ".")
from app.routes.v1.endpoints.flights import delay_minutes  # noqa: E402
from app.routes.v1.endpoints.router import api_router  # noqa: E402

app = FastAPI()
app.include_router(api_router)
client = TestClient(app)

FLIGHT = {
    "flight": "W46158",
    "flight_slug": "w4-6158",
    "airline": "Wizz Air Malta",
    "status": "Delayed",
    "date": "28 Nov 2026",
    "source_url": "https://www.avionio.com/en/flight/w4-6158",
    "departure": {"airport": "KSC", "city": "Kosice", "scheduled_time": "14:50",
                  "actual_time": "15:15", "gate": "B4", "terminal": None, "checkin": None},
    "arrival": {"airport": "FCO", "city": "Rome", "scheduled_time": "23:20",
                "actual_time": None, "gate": None, "terminal": "1", "baggage": "26"},
}
BOARD = {"airport": "KSC", "board": "departures", "source_url": "x", "flights": []}


class DelayTests(unittest.TestCase):
    def test_delay(self):
        self.assertEqual(delay_minutes("14:50", "15:15"), 25)
        self.assertEqual(delay_minutes("14:50", "14:40"), -10)

    def test_midnight(self):
        self.assertEqual(delay_minutes("23:50", "00:20"), 30)
        self.assertEqual(delay_minutes("00:10", "23:55"), -15)

    def test_missing(self):
        self.assertIsNone(delay_minutes("14:50", None))
        self.assertIsNone(delay_minutes("--", "15:00"))


@patch("app.avionio.get_flight", return_value=FLIGHT)
class AirportFlightTests(unittest.TestCase):
    def test_flight_via_departure_airport(self, _):
        r = client.get("/api/v1/airports/ksc/flights/W46158")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["departure"]["delay_min"], 25)
        self.assertIsNone(data["arrival"]["delay_min"])
        self.assertIn("fetched_at", data)

    def test_flight_via_arrival_airport(self, _):
        self.assertEqual(client.get("/api/v1/airports/FCO/flights/W46158").status_code, 200)

    def test_flight_wrong_airport(self, _):
        r = client.get("/api/v1/airports/VIE/flights/W46158")
        self.assertEqual(r.status_code, 404)
        self.assertIn("VIE", r.json()["detail"])

    def test_plain_flight(self, _):
        self.assertEqual(client.get("/api/v1/flights/W46158").status_code, 200)


class NotFoundTests(unittest.TestCase):
    @patch("app.avionio.get_flight", return_value=None)
    def test_unknown_flight(self, _):
        self.assertEqual(client.get("/api/v1/airports/KSC/flights/ZZ1").status_code, 404)
        self.assertEqual(client.get("/api/v1/flights/ZZ1").status_code, 404)

    @patch("app.avionio.get_board", return_value=None)
    def test_board_unavailable(self, _):
        self.assertEqual(client.get("/api/v1/airports/KSC/board").status_code, 502)

    @patch("app.avionio.get_board", return_value=BOARD)
    def test_board_ok(self, mock):
        r = client.get("/api/v1/airports/KSC/board?type=arrivals")
        self.assertEqual(r.status_code, 200)
        mock.assert_called_with("KSC", "arrivals")

    def test_board_bad_type(self):
        self.assertEqual(client.get("/api/v1/airports/KSC/board?type=foo").status_code, 422)

    def test_airports_list(self):
        codes = [a["iata"] for a in client.get("/api/v1/airports").json()]
        self.assertIn("KSC", codes)


if __name__ == "__main__":
    unittest.main(verbosity=2)
