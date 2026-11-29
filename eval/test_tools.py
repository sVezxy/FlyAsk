"""Offline tests for app/tools.py and dynamic source verification (no model, no network).

Usage:
    python eval/test_tools.py
    python -m unittest eval/test_tools.py
"""
import sys
import unittest
from unittest.mock import patch

from langchain_core.documents import Document
from langchain_core.messages import ToolMessage

sys.path.insert(0, '.')
from app import tools  # noqa: E402
from app.airport_context import AirportCtx, default_airport, resolve_airport  # noqa: E402
from app.agent import get_source, verified_source_ids  # noqa: E402


FAKE_BOARD = {
    'airport': 'KSC',
    'board': 'departures',
    'source_url': 'https://www.avionio.com/widget/en/ksc/departures',
    'flights': [
        {
            'time': '20:40', 'date': '28 Nov', 'airport_iata': 'LTN', 'city': 'London',
            'flight': 'W95454', 'flight_slug': 'w9-5454',
            'flight_url': 'https://www.avionio.com/en/flight/w9-5454',
            'airline': 'Wizz Air UK', 'status': 'Estimated 21:17',
            'codeshares': [{'flight': 'XX100', 'flight_slug': 'xx-100', 'airline': 'Partner'}],
        },
        {
            'time': '14:55', 'date': '29 Nov', 'airport_iata': 'VIE', 'city': 'Vienna',
            'flight': 'OS652', 'flight_slug': 'os-652',
            'flight_url': 'https://www.avionio.com/en/flight/os-652',
            'airline': 'Austrian', 'status': 'Scheduled', 'codeshares': [],
        },
    ],
}

FAKE_FLIGHT = {
    'flight': 'OS652', 'flight_slug': 'os-652', 'airline': 'Austrian',
    'status': 'Landed 16:01', 'date': '28 Nov 2026',
    'source_url': 'https://www.avionio.com/en/flight/os-652',
    'departure': {
        'airport': 'KSC', 'city': 'Kosice', 'scheduled_time': '14:55',
        'scheduled_date': '28 Nov', 'status': 'Departed', 'actual_time': '15:21',
        'actual_date': '28 Nov', 'terminal': None, 'gate': '00A', 'checkin': None,
    },
    'arrival': {
        'airport': 'VIE', 'city': 'Vienna', 'scheduled_time': '15:55',
        'scheduled_date': '28 Nov', 'status': 'Landed', 'actual_time': '16:01',
        'actual_date': '28 Nov', 'terminal': '3', 'gate': 'F8', 'baggage': '04',
    },
}


class TestTools(unittest.TestCase):
    def setUp(self) -> None:
        tools.TOOL_SOURCES.clear()

    def test_find_service_and_get_transport_on_local_osm(self) -> None:
        food = tools.find_service.invoke({'category': 'food_and_drinks'})
        self.assertIn('Steward Bistrorante', food)
        self.assertTrue(food.startswith('[osm-'))

        cash = tools.find_service.invoke({'category': 'cash'})
        self.assertIn('Všeobecná úverová banka', cash)
        self.assertIn('24/7', cash)

        pharmacy = tools.find_service.invoke({'category': 'pharmacy'})
        self.assertEqual(pharmacy, tools.NO_DATA)

        tr = tools.get_transport.invoke({})   # database, or data/LZKZ/osm.json without one
        self.assertIn('bus line 23', tr)
        self.assertIn('Staničné námestie', tr)

    def test_tools_answer_for_the_requested_airport(self) -> None:
        bts = AirportCtx(iata='BTS', icao='LZIB', name='Bratislava Airport', city='Bratislava',
                         tz='Europe/Bratislava', country='SK')
        rows = [{'name': 'Dr. Max', 'subtype': 'pharmacy', 'location': None, 'opening_hours': None,
                 'details': None, 'phone': None, 'osm': 'osm-node-5167683756', 'manual_id': 'svc-1',
                 'source_title': 'OpenStreetMap', 'source_url': 'https://www.openstreetmap.org/node/5167683756',
                 'checked': '2026-11-29'}]
        with patch('app.tools._services_from_db', return_value=rows) as db:
            find = {t.name: t for t in tools.make_tools(bts)}['find_service']
            out = find.invoke({'category': 'pharmacy'})
        db.assert_called_once_with(bts, 'pharmacy')
        self.assertIn('[osm-node-5167683756] Dr. Max', out)
        self.assertIn('Opening hours: not published', out)

        with patch('app.tools._services_from_db', return_value=[]):
            find = {t.name: t for t in tools.make_tools(bts)}['find_service']
            self.assertEqual(find.invoke({'category': 'pharmacy'}), tools.NO_DATA)

    @patch('app.tools.search')
    def test_rules_of_another_country_are_swapped(self, mock_search) -> None:
        krk = AirportCtx(iata='KRK', icao='EPKK', name='Kraków Airport', city='Kraków',
                         tz='Europe/Warsaw', country='PL')
        mock_search.return_value = [
            (Document(page_content='EU pet passport.', metadata={'id': 'eu-pets-requirements', 'updated': 'x'}), 0.5),
            (Document(page_content='Slovak rule.', metadata={'id': 'sk-young-pets', 'updated': 'x'}), 0.6),
        ]
        applies = {
            'eu-pets-requirements': {'key': 'eu-pets-requirements', 'scope': 'eu', 'category': 'pets'},
            'pl-young-pets': {'key': 'pl-young-pets', 'scope': 'country', 'category': 'pets',
                              'title': 'Young pets in Poland', 'text': 'Polish rule.', 'source_title': 'Your Europe',
                              'source_url': 'https://europa.eu/pl', 'updated': '2026-11-29'},
        }
        with patch('app.tools._rules_for', return_value=(applies, {'sk-young-pets': 'pets'})):
            rules = {t.name: t for t in tools.make_tools(krk)}['airport_rules']
            out = rules.invoke({'query': 'puppy'})
        self.assertIn('[eu-pets-requirements]', out)
        self.assertIn('[pl-young-pets]', out)
        self.assertNotIn('sk-young-pets', out)
        self.assertEqual(get_source('pl-young-pets')['url'], 'https://europa.eu/pl')

    @patch('app.tools.search')
    def test_airport_own_rule_comes_with_the_eu_rule(self, mock_search) -> None:
        bts = AirportCtx(iata='BTS', icao='LZIB', name='Bratislava Airport', city='Bratislava',
                         tz='Europe/Bratislava', country='SK')
        mock_search.return_value = [
            (Document(page_content='Airline is liable.', metadata={'id': 'eu-baggage-lost-damaged', 'updated': 'x'}), 0.5),
        ]
        applies = {
            'eu-baggage-lost-damaged': {'key': 'eu-baggage-lost-damaged', 'scope': 'eu', 'category': 'baggage'},
            'bts-lost-found': {'key': 'bts-lost-found', 'scope': 'airport', 'category': 'baggage',
                               'title': 'Lost and found baggage – Bratislava Airport', 'text': 'Call +421 2 3303 3389.',
                               'source_title': 'Bratislava Airport – Baggage',
                               'source_url': 'https://www.bts.aero/en/services/baggage/', 'updated': '2026-11-29'},
        }
        with patch('app.tools._rules_for', return_value=(applies, {})):
            rules = {t.name: t for t in tools.make_tools(bts)}['airport_rules']
            out = rules.invoke({'query': 'my suitcase did not arrive'})
        self.assertTrue(out.startswith('[bts-lost-found]'))
        self.assertIn('[eu-baggage-lost-damaged]', out)
        self.assertEqual(get_source('bts-lost-found')['url'], 'https://www.bts.aero/en/services/baggage/')

    def test_no_airport_means_the_default_one(self) -> None:
        self.assertEqual(resolve_airport(None), default_airport())
        self.assertEqual(resolve_airport(''), default_airport())

    @patch('app.tools.search')
    def test_airport_rules(self, mock_search) -> None:
        doc = Document(
            page_content='Liquids must be in containers up to 100 ml.',
            metadata={'id': 'eu-luggage-en-0', 'updated': '2026-11-28'},
        )
        mock_search.return_value = [(doc, 0.85)]
        out = tools.airport_rules.invoke({'query': 'liquids'})
        self.assertIn('[eu-luggage-en-0]', out)
        self.assertIn('100 ml', out)

        mock_search.return_value = []
        self.assertEqual(tools.airport_rules.invoke({'query': 'casino'}), tools.NO_DATA)

    @patch('app.tools.avionio.get_board')
    def test_flight_board_and_filter(self, mock_board) -> None:
        mock_board.return_value = FAKE_BOARD
        out = tools.flight_board.invoke({'board': 'departures', 'destination_or_origin': 'London'})
        self.assertIn('[avionio-ksc-departures]', out)
        self.assertIn('W95454', out)
        self.assertNotIn('OS652', out)
        self.assertIsNotNone(get_source('avionio-ksc-departures'))

        self.assertEqual(
            tools.flight_board.invoke({'board': 'departures', 'destination_or_origin': 'Tokyo'}),
            tools.NO_DATA,
        )

    @patch('app.tools.avionio.get_flight')
    def test_flight_status_and_dynamic_source_verification(self, mock_flight) -> None:
        mock_flight.return_value = FAKE_FLIGHT
        out = tools.flight_status.invoke({'flight': 'OS652'})
        self.assertIn('[avionio-os-652]', out)
        self.assertIn('KSC Kosice', out)
        self.assertIn('VIE Vienna', out)
        self.assertIn('gate: 00A', out)
        self.assertIn('terminal: not published', out)

        messages = [
            ToolMessage(content=out, name='flight_status', tool_call_id='1'),
            ToolMessage(content='[fake-source] hallucinated', name='AgentAnswer', tool_call_id='2'),
        ]
        verified = verified_source_ids(messages, ['avionio-os-652', 'fake-source', 'unknown'])
        self.assertEqual(verified, ['avionio-os-652'])
        self.assertEqual(get_source('avionio-os-652')['url'], 'https://www.avionio.com/en/flight/os-652')

        mock_flight.return_value = None
        self.assertEqual(tools.flight_status.invoke({'flight': 'ZZ999'}), tools.NO_DATA)

    def test_eu_rules_compensation_tables_intact(self) -> None:
        import json
        from pathlib import Path

        for icao in ('LZKZ', 'LOWW'):
            path = Path('data') / icao / 'docs' / 'eu_rules.jsonl'
            docs = [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]
            full_tables = [d for d in docs if '250 |' in d['text'] and '400 |' in d['text'] and '600 |' in d['text']]
            broken_tables = [d['id'] for d in docs if '250 |' in d['text'] and '600 |' not in d['text']]
            self.assertGreaterEqual(len(full_tables), 8, f'{icao} should have full EN+local compensation tables')
            self.assertEqual(broken_tables, [], f'{icao} has split compensation tables: {broken_tables}')
            self.assertFalse(any('X (Twitter)' in d['text'] for d in docs), f'{icao} still contains share footer noise')


if __name__ == '__main__':
    unittest.main()
