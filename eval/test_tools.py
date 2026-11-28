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

        tr = tools.get_transport.invoke({})
        self.assertIn('Letisko', tr)
        self.assertIn('bus line 23', tr)
        self.assertIn('Staničné námestie', tr)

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


if __name__ == '__main__':
    unittest.main()
