"""Offline tests for /api/v1 airport & flight endpoints (avionio is mocked).

Usage:
    python eval/test_flights_api.py
    python -m unittest eval/test_flights_api.py
"""

import sys
import unittest
from datetime import date, datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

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


def pin_today(test, day):
    """Make "today at the airport" a fixed date in both endpoint modules."""
    for target in ("app.routes.v1.endpoints.flights.today_in", "app.routes.v1.endpoints.airports.today_in"):
        patcher = patch(target, return_value=day)
        patcher.start()
        test.addCleanup(patcher.stop)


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
    def setUp(self):
        pin_today(self, date(2026, 11, 28))  # FLIGHT is today's occurrence

    def test_flight_via_departure_airport(self, _):
        r = client.get("/api/v1/airports/ksc/flights/W46158")
        self.assertEqual(r.status_code, 200)
        data = r.json()
        self.assertEqual(data["departure"]["delay_min"], 25)
        self.assertIsNone(data["arrival"]["delay_min"])
        self.assertIn("fetched_at", data)
        self.assertFalse(data["outdated"])
        self.assertEqual(data["departure"]["gate"], "B4")

    def test_flight_via_arrival_airport(self, _):
        self.assertEqual(client.get("/api/v1/airports/FCO/flights/W46158").status_code, 200)

    def test_flight_wrong_airport(self, _):
        r = client.get("/api/v1/airports/VIE/flights/W46158")
        self.assertEqual(r.status_code, 404)
        self.assertIn("VIE", r.json()["detail"])

    def test_plain_flight(self, _):
        self.assertEqual(client.get("/api/v1/flights/W46158").status_code, 200)


YESTERDAY_LANDED = {**FLIGHT, "status": "Landed 16:01",
                    "departure": {**FLIGHT["departure"], "status": "Departed"},
                    "arrival": {**FLIGHT["arrival"], "status": "Landed", "actual_time": "16:01"}}
TODAY_BOARD = {"airport": "KSC", "board": "departures", "source_url": "x", "flights": [
    {"time": "14:55", "date": "28 Nov", "flight": "W46158", "codeshares": [], "status": "Scheduled"},
    {"time": "21:15", "date": "29 Nov", "flight": "XX1", "codeshares": [{"flight": "W46158"}], "status": "Estimated 21:20"},
]}


class OutdatedFlightTests(unittest.TestCase):
    """avionio returns yesterday's occurrence: never show it as today's status."""

    def setUp(self):
        pin_today(self, date(2026, 11, 29))

    @patch("app.avionio.get_board", return_value=TODAY_BOARD)
    @patch("app.avionio.get_flight", return_value=YESTERDAY_LANDED)
    def test_live_fields_dropped_and_time_from_board(self, _flight, board):
        data = client.get("/api/v1/airports/KSC/flights/W46158").json()
        self.assertTrue(data["outdated"])
        board.assert_called_with("KSC", "departures")
        dep, arr = data["departure"], data["arrival"]
        self.assertEqual((dep["scheduled_time"], dep["scheduled_date"]), ("21:15", "29 Nov"))  # codeshare row, today
        for leg in (dep, arr):
            self.assertEqual(leg["status"], "Scheduled")
            for key in ("actual_time", "gate", "terminal", "delay_min"):
                self.assertIsNone(leg[key], key)
        self.assertIsNone(arr["baggage"])
        self.assertIsNone(arr["scheduled_date"])
        self.assertEqual(data["status"], "Estimated 21:20")
        self.assertEqual(data["date"], "29 Nov 2026")

    @patch("app.avionio.get_board", return_value=BOARD)
    @patch("app.avionio.get_flight", return_value=YESTERDAY_LANDED)
    def test_not_on_board(self, *_):
        data = client.get("/api/v1/airports/KSC/flights/W46158").json()
        self.assertTrue(data["outdated"])
        self.assertEqual(data["status"], "Scheduled")
        self.assertIsNone(data["date"])
        self.assertEqual(data["departure"]["scheduled_time"], "14:50")
        self.assertIsNone(data["departure"]["scheduled_date"])
        self.assertIsNone(data["arrival"]["actual_time"])

    @patch("app.avionio.get_board", return_value=None)
    @patch("app.avionio.get_flight", return_value=YESTERDAY_LANDED)
    def test_board_down_still_hides_yesterday(self, *_):
        data = client.get("/api/v1/airports/KSC/flights/W46158").json()
        self.assertTrue(data["outdated"])
        self.assertNotIn("Landed", data["status"])

    @patch("app.avionio.get_board", return_value=TODAY_BOARD)
    @patch("app.avionio.get_flight", return_value=YESTERDAY_LANDED)
    def test_arrival_side_uses_arrivals_board(self, _flight, board):
        client.get("/api/v1/airports/FCO/flights/W46158")
        board.assert_called_with("FCO", "arrivals")

    @patch("app.avionio.get_flight", return_value=YESTERDAY_LANDED)
    def test_plain_endpoint_flags_outdated(self, _):
        self.assertTrue(client.get("/api/v1/flights/W46158").json()["outdated"])


class DateTests(unittest.TestCase):
    def test_board_date_year_rollover(self):
        from app.routes.v1.endpoints.flights import board_date
        self.assertEqual(board_date("2 Jan", date(2026, 12, 31)), date(2027, 1, 2))
        self.assertEqual(board_date("31 Dec", date(2027, 1, 1)), date(2026, 12, 31))
        self.assertIsNone(board_date("bad", date(2026, 1, 1)))


class StaleBoardTests(unittest.TestCase):
    def test_stale_only_for_past_scheduled(self):
        now = datetime.now(ZoneInfo("Europe/Bratislava"))
        def row(delta, status):
            t = now + delta
            return {"time": t.strftime("%H:%M"), "date": t.strftime("%d %b").lstrip("0"),
                    "flight": status, "status": status, "codeshares": []}
        board = {**BOARD, "flights": [row(timedelta(hours=-2), "Scheduled"),
                                      row(timedelta(hours=2), "Scheduled"),
                                      row(timedelta(hours=-2), "Landed 12:00")]}
        with patch("app.avionio.get_board", return_value=board):
            flights = client.get("/api/v1/airports/KSC/board").json()["flights"]
        self.assertEqual([f["stale"] for f in flights], [True, False, False])
        self.assertEqual(flights[0]["status"], "Scheduled")  # status itself unchanged


class SeedMatchesAirportsTests(unittest.TestCase):
    def test_every_site_airport_has_seed_data(self):
        from app.routes.v1.endpoints.airports import AIRPORTS
        from scripts.seed import COUNTRIES, EXTRA
        self.assertEqual({a["iata"] for a in AIRPORTS}, set(EXTRA))
        self.assertTrue({a["country"] for a in AIRPORTS} <= set(COUNTRIES))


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
