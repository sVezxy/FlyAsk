"""Offline tests for /api/v1/airports/{iata}/services and DB-down handling (SQLite in memory).

Usage:
    python eval/test_services_api.py
"""
import sys
import unittest
from datetime import date

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, ".")
from app.core.database import get_db  # noqa: E402
from app.models import Airport, Base, Country, Service, Source  # noqa: E402
from app.routes.v1.endpoints import rules, services  # noqa: E402


def make_app(override):
    app = FastAPI()
    app.include_router(services.router, prefix="/api/v1")
    app.include_router(rules.router, prefix="/api/v1")
    app.dependency_overrides[get_db] = override
    return TestClient(app)


class ServicesTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            db.add(Country(code="SK", name="Словаччина", in_eu=True, in_schengen=True, currency="EUR"))
            db.add(Airport(iata="KSC", icao="LZKZ", name="Košice", city="Košice", country_code="SK",
                           timezone="Europe/Bratislava"))
            atm_src = Source(title="OpenStreetMap", url="https://www.openstreetmap.org/node/1", checked_at=date(2026, 11, 28))
            cafe_src = Source(title="OpenStreetMap", url="https://www.openstreetmap.org/node/2", checked_at=date(2026, 11, 28))
            db.add_all([
                Service(airport_iata="KSC", category="cash", subtype="atm", name="VÚB ATM",
                        opening_hours="24/7", osm_type="node", osm_id=1, source=atm_src),
                Service(airport_iata="KSC", category="food_and_drinks", subtype="cafe", name="Propeller",
                        osm_type="node", osm_id=2, source=cafe_src),
            ])
            db.commit()
        maker = sessionmaker(bind=engine)

        def override():
            with maker() as s:
                yield s
        self.client = make_app(override)

    def test_list_with_sources(self):
        data = self.client.get("/api/v1/airports/ksc/services").json()
        self.assertEqual([s["name"] for s in data], ["VÚB ATM", "Propeller"])  # ordered by category
        self.assertEqual(data[0]["opening_hours"], "24/7")
        self.assertEqual(data[0]["source"]["url"], "https://www.openstreetmap.org/node/1")
        self.assertIsNone(data[1]["opening_hours"])

    def test_category_filter(self):
        data = self.client.get("/api/v1/airports/KSC/services?category=food_and_drinks").json()
        self.assertEqual([s["name"] for s in data], ["Propeller"])

    def test_unknown_airport(self):
        self.assertEqual(self.client.get("/api/v1/airports/XXX/services").status_code, 404)


class DatabaseDownTests(unittest.TestCase):
    def setUp(self):
        class Broken:
            def get(self, *a, **kw):
                raise OperationalError("SELECT 1", {}, Exception("connection refused"))
            scalars = get

        def override():
            yield Broken()
        self.client = make_app(override)

    def test_services_503(self):
        r = self.client.get("/api/v1/airports/KSC/services")
        self.assertEqual(r.status_code, 503)
        self.assertEqual(r.json()["detail"], services.DB_UNAVAILABLE)

    def test_rules_503(self):
        self.assertEqual(self.client.get("/api/v1/airports/KSC/rules").status_code, 503)


if __name__ == "__main__":
    unittest.main(verbosity=2)
