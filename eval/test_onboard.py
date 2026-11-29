"""Offline unit tests for automatic airport onboarding (app/service/onboard.py + API hooks).

Uses mocked Overpass/Nominatim/Open-Meteo responses and an in-memory SQLite database
(no Docker, no network calls).

Usage:
    python -m unittest eval/test_onboard.py -v
"""
import sys
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

sys.path.insert(0, ".")
from app.airport_context import resolve_airport  # noqa: E402
from app.models import Airport, Base, Country  # noqa: E402
from app.routes.v1.endpoints.router import api_router  # noqa: E402
from app.service import onboard  # noqa: E402

app = FastAPI()
app.include_router(api_router)
client = TestClient(app)


class FakeResp:
    def __init__(self, status_code: int = 200, payload=None) -> None:
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


PRG_OVERPASS = [{
    "type": "way", "id": 1001,
    "center": {"lat": 50.1025, "lon": 14.256},
    "tags": {"aeroway": "aerodrome", "iata": "PRG", "icao": "LKPR", "name:en": "Václav Havel Airport Prague"},
}]
MUC_OVERPASS = [{
    "type": "way", "id": 1002,
    "center": {"lat": 48.3537, "lon": 11.786},
    "tags": {"aeroway": "aerodrome", "iata": "MUC", "icao": "EDDM", "name:en": "Munich International Airport"},
}]
DXB_OVERPASS = [{
    "type": "way", "id": 1003,
    "center": {"lat": 25.2515, "lon": 55.3702},
    "tags": {"aeroway": "aerodrome", "iata": "DXB", "icao": "OMDB", "name:en": "Dubai International Airport"},
}]


class TestAutoOnboard(unittest.TestCase):
    def setUp(self) -> None:
        onboard.clear_runtime_airports()

    def tearDown(self) -> None:
        onboard.clear_runtime_airports()

    @patch("app.service.onboard.requests.get")
    @patch("app.service.onboard._overpass")
    def test_discover_airport_cleans_suburb_city_and_maps_eu(self, mock_ov, mock_get) -> None:
        mock_ov.return_value = MUC_OVERPASS
        mock_get.side_effect = [
            FakeResp(200, {"timezone": "Europe/Berlin"}),
            FakeResp(200, {"address": {"country_code": "de", "country": "Germany", "municipality": "Oberding (VGem)"}}),
        ]
        info = onboard.discover_airport("MUC")
        self.assertIsNotNone(info)
        self.assertEqual(info["iata"], "MUC")
        self.assertEqual(info["icao"], "EDDM")
        self.assertEqual(info["city"], "Munich")  # extracted from airport name, not Oberding suburb
        self.assertEqual(info["country_code"], "DE")
        self.assertEqual(info["lang"], "de")
        self.assertTrue(info["in_eu"])
        self.assertEqual(info["currency"], "EUR")

        mock_ov.return_value = []
        self.assertIsNone(onboard.discover_airport("ZZZ"))

    @patch("app.service.transport_import.sync_transport", return_value={"status": "ok", "routes": 2})
    @patch("app.service.osm_import.sync_airport", return_value={"status": "ok", "added": 5})
    @patch("app.service.onboard.discover_airport")
    def test_onboard_persists_to_db_and_triggers_osm_sync(self, mock_disc, mock_sync_svc, mock_sync_tr) -> None:
        mock_disc.return_value = {
            "iata": "PRG", "icao": "LKPR", "name": "Václav Havel Airport Prague",
            "city": "Prague", "country": "Czechia", "country_code": "CZ", "lang": None,
            "timezone": "Europe/Prague", "lat": 50.1025, "lon": 14.256,
            "in_eu": True, "in_schengen": True, "currency": "CZK",
        }
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        Session = sessionmaker(bind=engine)

        with Session() as db:
            out = onboard.onboard_airport("PRG", db=db, sync_osm=True)
            self.assertEqual(out["iata"], "PRG")
            self.assertEqual(out["city"], "Prague")
            self.assertIsNotNone(db.get(Country, "CZ"))
            row = db.get(Airport, "PRG")
            self.assertIsNotNone(row)
            self.assertEqual(row.icao, "LKPR")
            mock_sync_svc.assert_called_once()
            mock_sync_tr.assert_called_once()

            # Second lookup hits cache/DB without calling discover_airport again
            out2 = onboard.onboard_airport("PRG", db=db)
            self.assertEqual(out2["iata"], "PRG")
            self.assertEqual(mock_disc.call_count, 1)

    @patch("app.service.onboard.requests.get")
    @patch("app.service.onboard._overpass")
    def test_api_onboard_list_weather_and_chat_context(self, mock_ov, mock_get) -> None:
        mock_ov.return_value = DXB_OVERPASS
        mock_get.side_effect = [
            FakeResp(200, {"timezone": "Asia/Dubai"}),
            FakeResp(200, {"address": {"country_code": "ae", "country": "United Arab Emirates", "city": "Dubai"}}),
        ]

        # Avoid real DB connection attempts in offline test
        with patch("app.core.database.SessionLocal", side_effect=RuntimeError("no docker")):
            r = client.post("/api/v1/airports/onboard", json={"query": "DXB"})
            self.assertEqual(r.status_code, 200)
            body = r.json()
            self.assertEqual(body["iata"], "DXB")
            self.assertEqual(body["city"], "Dubai")
            self.assertEqual(body["timezone"], "Asia/Dubai")

            # Appears in /api/v1/airports immediately
            codes = [a["iata"] for a in client.get("/api/v1/airports").json()]
            self.assertIn("KSC", codes)
            self.assertIn("DXB", codes)

            # Weather endpoint works for DXB using runtime onboarded coords!
            fake_now = {"current": {"time": "2026-11-29T14:00", "temp": 27.5, "kind": "clear", "precip": 0, "wind": 12}, "hours": []}
            with patch("app.weather.now_and_next", return_value=fake_now) as mock_wx:
                from app.routes.v1.endpoints.weather import get_weather
                from eval.test_weather import FakeDB
                wx_res = get_weather("DXB", None, db=FakeDB())
                self.assertEqual(wx_res["here"]["city"], "Dubai")
                self.assertEqual(wx_res["here"]["current"]["temp"], 27.5)
                mock_wx.assert_called_once_with(25.2515, 55.3702)

            # Chat resolve_airport resolves DXB cleanly even without DB
            from sqlalchemy.exc import OperationalError
            with patch("app.core.database.SessionLocal", side_effect=OperationalError("stmt", {}, Exception("down"))):
                ctx = resolve_airport("DXB")
                self.assertEqual(ctx.iata, "DXB")
                self.assertEqual(ctx.icao, "OMDB")
                self.assertEqual(ctx.city, "Dubai")

            # Unknown query -> 404
            mock_ov.return_value = []
            self.assertEqual(client.post("/api/v1/airports/onboard", json={"query": "ZZZ"}).status_code, 404)


if __name__ == "__main__":
    unittest.main()
