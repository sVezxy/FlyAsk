"""Offline tests: site languages per airport country (UK + EN + the country's language).

KSC, BTS (Slovakia) -> sk, VIE (Austria) -> de, KRK (Poland) -> pl. The agent must know every
language the site offers, and fixed texts must exist in all of them (no LLM, no database).

Usage:
    python eval/test_languages.py
"""
import sys
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, ".")
from app import main  # noqa: E402
from app.agent import make_prompt  # noqa: E402
from app.airport_context import AirportCtx, UnknownAirport  # noqa: E402
from app.routes.v1.endpoints.airports import AIRPORTS  # noqa: E402
from app.settings import FALLBACK, FALLBACK_PLAIN, LANGUAGES, UNAVAILABLE, UNAVAILABLE_PLAIN  # noqa: E402
from scripts.seed import COUNTRIES  # noqa: E402

SITE_LANGS = {"uk", "en"} | {a["lang"] for a in AIRPORTS}
EXPECTED = {"KSC": ("SK", "sk"), "BTS": ("SK", "sk"), "VIE": ("AT", "de"), "KRK": ("PL", "pl")}
# a word that only appears in the right language's fixed text
MARKERS = {"uk": "аеропорт", "en": "airport", "sk": "letisk", "de": "Informationsschalter", "pl": "lotnisk"}

KRK = AirportCtx(iata="KRK", icao="EPKK", name="Kraków Airport", city="Kraków", tz="Europe/Warsaw", country="PL")
VIE = AirportCtx(iata="VIE", icao="LOWW", name="Vienna International", city="Vienna", tz="Europe/Vienna", country="AT")


class AirportLanguageTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)

    def test_api_gives_each_airport_its_country_language(self):
        data = {a["iata"]: a for a in self.client.get("/api/v1/airports").json()}
        for iata, (country, lang) in EXPECTED.items():
            with self.subTest(iata):
                self.assertEqual((data[iata]["country_code"], data[iata]["lang"]), (country, lang))

    def test_country_code_matches_seed(self):
        for a in AIRPORTS:
            with self.subTest(a["iata"]):
                self.assertEqual(COUNTRIES[a["country"]]["code"], a["country_code"])

    def test_agent_knows_every_site_language(self):
        self.assertLessEqual(SITE_LANGS, set(LANGUAGES))

    def test_prompt_asks_for_the_chosen_language(self):
        for lang, airport, word in [("pl", KRK, "Polish"), ("de", VIE, "German"), ("sk", None, "Slovak"),
                                    ("uk", KRK, "Ukrainian"), ("en", VIE, "English")]:
            with self.subTest(lang):
                self.assertIn(f"Answer in {word}.", make_prompt(lang, None, airport))

    def test_fixed_texts_in_every_language(self):
        for name, table in [("FALLBACK", FALLBACK), ("UNAVAILABLE", UNAVAILABLE),
                            ("FALLBACK_PLAIN", FALLBACK_PLAIN), ("UNAVAILABLE_PLAIN", UNAVAILABLE_PLAIN),
                            ("UNKNOWN_AIRPORT", main.UNKNOWN_AIRPORT)]:
            for lang in SITE_LANGS:
                with self.subTest(table=name, lang=lang):
                    self.assertIn(lang, table)
                    self.assertTrue(table[lang].strip())

    def test_phone_only_in_texts_for_the_default_airport(self):
        if main.AIRPORT.get("phone"):
            for lang in SITE_LANGS:
                self.assertIn(main.AIRPORT["phone"], FALLBACK[lang])
                self.assertNotIn(main.AIRPORT["phone"], FALLBACK_PLAIN[lang])


class AskLanguageTests(unittest.TestCase):
    """/ask answers fixed texts in the passenger's language without calling the agent."""

    def setUp(self):
        self.client = TestClient(main.app)

    def ask(self, lang, **kw):
        return self.client.post("/ask", json={"question": "Kde je lekáreň?", "lang": lang, "airport": "KRK", **kw}).json()

    def test_unknown_airport_in_every_language(self):
        with patch.object(main, "resolve_airport", side_effect=UnknownAirport("XXX")), \
                patch.object(main, "run_agent") as agent:
            for lang in SITE_LANGS:
                with self.subTest(lang):
                    out = self.ask(lang)
                    self.assertEqual(out["answer"], main.UNKNOWN_AIRPORT[lang])
                    self.assertEqual(out["sources"], [])
            agent.assert_not_called()

    def test_agent_failure_answers_in_the_chosen_language(self):
        with patch.object(main, "resolve_airport", return_value=KRK), \
                patch.object(main, "run_agent", side_effect=RuntimeError("LLM down")):
            for lang in SITE_LANGS:
                with self.subTest(lang):
                    answer = self.ask(lang)["answer"]
                    self.assertEqual(answer, UNAVAILABLE_PLAIN[lang])    # KRK is not the default airport
                    self.assertIn(MARKERS[lang].lower(), answer.lower())

    def test_language_reaches_the_agent(self):
        captured = {}

        def fake_agent(question, lang, flight, airport):
            captured.update(lang=lang, airport=airport.iata)
            raise RuntimeError("stop here")
        with patch.object(main, "resolve_airport", return_value=VIE), patch.object(main, "run_agent", fake_agent):
            self.client.post("/ask", json={"question": "Wo ist die Apotheke?", "lang": "de", "airport": "VIE"})
        self.assertEqual(captured, {"lang": "de", "airport": "VIE"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
