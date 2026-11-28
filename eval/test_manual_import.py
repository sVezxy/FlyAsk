"""Offline tests for records.csv -> rules import and the rules endpoint (SQLite in memory).

Usage:
    python eval/test_manual_import.py
"""
import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.insert(0, ".")
from app.core.database import get_db  # noqa: E402
from app.models import Airport, Base, Country, Rule, Source  # noqa: E402
from app.routes.v1.endpoints import rules as rules_endpoint  # noqa: E402
from app.service.manual_import import import_records, read_records  # noqa: E402
from scripts.export_docs import export_rules  # noqa: E402

COLS = ["id", "type", "scope", "country", "airport", "category", "title", "text", "verdict",
        "location", "opening_hours", "url", "source_title", "license", "checked_at"]
URL = "https://europa.eu/x"


def row(**kw):
    base = dict(id="eu-cash", type="rule", scope="eu", country="", airport="", category="cash",
                title="Cash", text="Declare 10k.", verdict="declare", location="", opening_hours="",
                url=URL, source_title="Your Europe", license="© EU", checked_at="2026-11-28")
    return {**base, **kw}


def write_csv(rows):
    f = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="", encoding="utf-8")
    w = csv.DictWriter(f, fieldnames=COLS)
    w.writeheader()
    w.writerows(rows)
    f.close()
    return f.name


class Base_(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                                    poolclass=StaticPool)
        Base.metadata.create_all(self.engine)
        self.db = Session(self.engine)
        self.db.add_all([
            Country(code="SK", name="Словаччина", in_eu=True, in_schengen=True, currency="EUR"),
            Country(code="AT", name="Австрія", in_eu=True, in_schengen=True, currency="EUR"),
        ])
        self.db.add_all([
            Airport(iata="KSC", icao="LZKZ", name="Košice", city="Košice", country_code="SK", timezone="Europe/Bratislava"),
            Airport(iata="VIE", icao="LOWW", name="Vienna", city="Vienna", country_code="AT", timezone="Europe/Vienna"),
        ])
        self.db.commit()

    def tearDown(self):
        self.db.close()


class ReadTests(Base_):
    def test_valid(self):
        self.assertEqual(len(read_records(write_csv([row()]))), 1)

    def test_errors_listed(self):
        bad = [row(url=""), row(id="a", scope="country"), row(id="b", verdict="maybe"),
               row(id="c", checked_at="28.11"), row(id="d", type="service")]
        with self.assertRaises(ValueError) as ctx:
            read_records(write_csv(bad))
        msg = str(ctx.exception)
        for text in ("missing ['url']", "needs `country`", "verdict", "YYYY-MM-DD", "not supported"):
            self.assertIn(text, msg)

    def test_duplicate_id(self):
        with self.assertRaises(ValueError):
            read_records(write_csv([row(), row()]))


class ImportTests(Base_):
    def test_add_update_remove(self):
        s = import_records(self.db, [row(), row(id="sk-x", scope="country", country="SK", url=URL + "2")])
        self.assertEqual((s["added"], s["sources"]), (2, 2))
        s = import_records(self.db, [row(text="Changed.")])
        self.assertEqual((s["updated"], s["removed"]), (1, 1))
        self.assertEqual(self.db.query(Rule).one().text, "Changed.")

    def test_reimport_unchanged_and_shared_source(self):
        rows = [row(), row(id="eu-cash-2")]
        import_records(self.db, rows)
        s = import_records(self.db, rows)
        self.assertEqual(s["unchanged"], 2)
        self.assertEqual(self.db.query(Source).count(), 1)

    def test_export_per_airport(self):
        import_records(self.db, [row(), row(id="sk-x", scope="country", country="SK")])
        with tempfile.TemporaryDirectory() as d:
            for icao in ("LZKZ", "LOWW"):  # both airports have agent data
                (Path(d) / icao).mkdir()
                (Path(d) / icao / "profile.json").write_text("{}")
            export_rules(self.db, Path(d))

            def docs(icao):
                lines = (Path(d) / icao / "docs" / "curated_rules.jsonl").read_text().splitlines()
                return [json.loads(line) for line in lines]
            ksc, vie = docs("LZKZ"), docs("LOWW")
        self.assertEqual(sorted(x["id"] for x in ksc), ["eu-cash", "sk-x"])
        self.assertEqual([x["id"] for x in vie], ["eu-cash"])  # Slovak rule not in Vienna
        self.assertEqual(ksc[0]["category"], "rule")
        self.assertEqual(ksc[0]["url"], URL)

    def test_export_refuses_id_clash(self):
        import_records(self.db, [row()])
        with tempfile.TemporaryDirectory() as d:
            docs = Path(d) / "LZKZ" / "docs"
            docs.mkdir(parents=True)
            (Path(d) / "LZKZ" / "profile.json").write_text("{}")
            (docs / "eu_rules.jsonl").write_text('{"id": "eu-cash"}\n')
            with self.assertRaises(ValueError):
                export_rules(self.db, Path(d))

    def test_export_skips_airport_without_agent_data(self):
        import_records(self.db, [row()])
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("no airport", export_rules(self.db, Path(d)))


class EndpointTests(Base_):
    def setUp(self):
        super().setUp()
        import_records(self.db, [row(), row(id="sk-x", scope="country", country="SK", category="pets"),
                                 row(id="at-x", scope="country", country="AT", category="pets")])
        maker = sessionmaker(bind=self.engine)

        def override():
            with maker() as s:
                yield s
        app = FastAPI()
        app.include_router(rules_endpoint.router, prefix="/api/v1")
        app.dependency_overrides[get_db] = override
        self.client = TestClient(app)

    def test_rules_for_airport(self):
        keys = {r["key"] for r in self.client.get("/api/v1/airports/ksc/rules").json()}
        self.assertEqual(keys, {"eu-cash", "sk-x"})  # no Austrian rule at Košice

    def test_category_filter_and_source(self):
        data = self.client.get("/api/v1/airports/VIE/rules?category=pets").json()
        self.assertEqual([r["key"] for r in data], ["at-x"])
        self.assertEqual(data[0]["source"]["url"], URL)

    def test_unknown_airport(self):
        self.assertEqual(self.client.get("/api/v1/airports/XXX/rules").status_code, 404)


if __name__ == "__main__":
    unittest.main(verbosity=2)
