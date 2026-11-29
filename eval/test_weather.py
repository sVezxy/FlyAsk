"""Offline tests for the weather widget backend: app/weather.py + /airports/{iata}/weather.

Open-Meteo, avionio and the database are faked (no network).

Usage:
    python eval/test_weather.py
"""
import sys
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

sys.path.insert(0, '.')
from app import weather  # noqa: E402
from app.routes.v1.endpoints import weather as endpoint  # noqa: E402


def hourly(start: str, n: int, temp: float = 5.0, code: int = 61) -> dict:
    t0 = datetime.fromisoformat(start)
    return {
        'time': [(t0 + timedelta(hours=i)).strftime('%Y-%m-%dT%H:%M') for i in range(n)],
        'temperature_2m': [temp + i for i in range(n)], 'precipitation': [1.2] * n,
        'precipitation_probability': [80] * n, 'weather_code': [code] * n, 'wind_speed_10m': [20.0] * n,
    }


class FakeResponse:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


class FakeDB:
    """db.get(Airport, code) -> a row with coordinates for our airports only."""
    ROWS = {'KSC': SimpleNamespace(iata='KSC', city='Košice', lat=48.66, lon=21.24),
            'VIE': SimpleNamespace(iata='VIE', city='Vienna', lat=48.11, lon=16.57)}

    def get(self, _model, code):
        return self.ROWS.get(code)


FLIGHT = {
    'flight': 'OS652', 'date': '29 Nov 2026', 'status': 'Scheduled',
    'departure': {'airport': 'KSC', 'city': 'Kosice', 'scheduled_time': '14:55', 'scheduled_date': '29 Nov'},
    'arrival': {'airport': 'VIE', 'city': 'Vienna', 'scheduled_time': '15:55', 'scheduled_date': '29 Nov'},
}


class TestWeather(unittest.TestCase):
    def setUp(self) -> None:
        weather.clear_cache()

    def test_wmo_codes_become_words(self) -> None:
        self.assertEqual(weather.kind(0), 'clear')
        self.assertEqual(weather.kind(2), 'partly')
        self.assertEqual(weather.kind(3), 'cloudy')
        self.assertEqual(weather.kind(45), 'fog')
        self.assertEqual(weather.kind(63), 'rain')
        self.assertEqual(weather.kind(75), 'snow')
        self.assertEqual(weather.kind(81), 'showers')
        self.assertEqual(weather.kind(95), 'thunder')
        self.assertEqual(weather.kind(None), 'unknown')

    @patch('app.weather.requests.get')
    def test_now_and_next_hours_and_cache(self, get) -> None:
        get.return_value = FakeResponse({
            'current': {'time': '2026-11-29T14:15', 'temperature_2m': 3.4, 'precipitation': 0.0,
                        'weather_code': 3, 'wind_speed_10m': 12.0},
            'hourly': hourly('2026-11-29T14:00', 7),
        })
        out = weather.now_and_next(48.66, 21.24)
        self.assertEqual(out['current']['kind'], 'cloudy')
        self.assertEqual(len(out['hours']), 6)
        self.assertEqual(out['hours'][0]['time'], '2026-11-29T15:00')   # current hour skipped
        weather.now_and_next(48.66, 21.24)
        self.assertEqual(get.call_count, 1)                              # second call from cache

    @patch('app.weather.requests.get')
    def test_around_landing_and_horizon(self, get) -> None:
        get.return_value = FakeResponse({'hourly': hourly('2026-11-29T14:00', 6)})
        hours = weather.around(48.11, 16.57, datetime(2026, 11, 29, 15, 55))
        params = get.call_args.kwargs['params']
        self.assertEqual(params['start_hour'], '2026-11-29T14:00')
        self.assertEqual(params['end_hour'], '2026-11-29T19:00')
        self.assertEqual(len(hours), 6)

        far = datetime.now() + timedelta(days=30)
        self.assertEqual(weather.around(48.11, 16.57, far), [])

    @patch('app.weather.requests.get', side_effect=weather.requests.ConnectionError('down'))
    def test_open_meteo_down(self, _get) -> None:
        self.assertIsNone(weather.now_and_next(48.66, 21.24))
        self.assertIsNone(weather.around(48.66, 21.24, datetime.now()))
        self.assertIsNone(weather.geocode('London'))

    @patch('app.weather.requests.get')
    def test_geocode_picks_the_biggest_city(self, get) -> None:
        get.return_value = FakeResponse({'results': [
            {'name': 'London', 'latitude': 42.98, 'longitude': -81.25, 'population': 383822},
            {'name': 'London', 'latitude': 51.51, 'longitude': -0.13, 'population': 8961989},
        ]})
        self.assertEqual(weather.geocode('London'), (51.51, -0.13))

    def test_landing_time(self) -> None:
        self.assertEqual(endpoint.landing_time(FLIGHT, 'Europe/Vienna'), datetime(2026, 11, 29, 15, 55))
        late = {**FLIGHT, 'arrival': {**FLIGHT['arrival'], 'actual_time': '16:20'}}
        self.assertEqual(endpoint.landing_time(late, None).strftime('%H:%M'), '16:20')
        # no arrival date: departs 23:30, lands 00:40 -> the next day
        night = {**FLIGHT, 'departure': {**FLIGHT['departure'], 'scheduled_time': '23:30'},
                 'arrival': {'airport': 'VIE', 'city': 'Vienna', 'scheduled_time': '00:40', 'scheduled_date': None}}
        self.assertEqual(endpoint.landing_time(night, None), datetime(2026, 11, 30, 0, 40))
        self.assertIsNone(endpoint.landing_time({**FLIGHT, 'arrival': {'scheduled_time': None}}, None))


NOW = {'current': {'time': '2026-11-29T14:15', 'temp': 3.0, 'kind': 'cloudy', 'precip': 0, 'wind': 10},
       'hours': []}


class TestWeatherEndpoint(unittest.TestCase):
    @patch('app.weather.around', return_value=[{'time': '2026-11-29T15:00', 'temp': 5}])
    @patch('app.weather.now_and_next', return_value=NOW)
    @patch('app.routes.v1.endpoints.weather.get_airport_flight', return_value=FLIGHT)
    def test_departing_flight_gets_the_destination(self, _flight, now, around) -> None:
        out = endpoint.get_weather('ksc', 'OS652', db=FakeDB())
        now.assert_called_once_with(48.66, 21.24)
        self.assertEqual(around.call_args.args[:2], (48.11, 16.57))       # Vienna from the database
        self.assertEqual(out['here']['city'], 'Košice')
        self.assertEqual(out['arrival']['iata'], 'VIE')
        self.assertFalse(out['arrival']['here'])
        self.assertEqual(out['arrival']['at'], '2026-11-29T15:55')
        self.assertEqual(out['source']['url'], 'https://open-meteo.com/')

    @patch('app.weather.geocode', return_value=(51.51, -0.13))
    @patch('app.weather.around', return_value=[])
    @patch('app.weather.now_and_next', return_value=NOW)
    def test_destination_outside_our_database_is_geocoded(self, _now, around, geocode) -> None:
        london = {**FLIGHT, 'arrival': {'airport': 'LTN', 'city': 'London', 'scheduled_time': '20:40',
                                        'scheduled_date': '29 Nov'}}
        with patch('app.routes.v1.endpoints.weather.get_airport_flight', return_value=london):
            out = endpoint.get_weather('KSC', 'W95454', db=FakeDB())
        geocode.assert_called_once_with('London')
        self.assertEqual(out['arrival']['hours'], [])                     # beyond the horizon

    @patch('app.weather.now_and_next', return_value=NOW)
    def test_unknown_flight_keeps_the_widget(self, _now) -> None:
        with patch('app.routes.v1.endpoints.weather.get_airport_flight', side_effect=HTTPException(404)):
            out = endpoint.get_weather('KSC', 'ZZ999', db=FakeDB())
        self.assertIsNone(out['arrival'])
        self.assertEqual(out['here']['current']['temp'], 3.0)

    @patch('app.weather.now_and_next', return_value=None)
    def test_open_meteo_down_is_502(self, _now) -> None:
        with self.assertRaises(HTTPException) as e:
            endpoint.get_weather('KSC', None, db=FakeDB())
        self.assertEqual(e.exception.status_code, 502)


class TestChatWeatherTool(unittest.TestCase):
    """The chat's `weather` tool: same Open-Meteo data, per open airport, at a given landing time."""
    VIE = SimpleNamespace(iata='VIE', icao='LOWW', name='Vienna International', city='Vienna',
                          tz='Europe/Vienna', country='AT')

    def setUp(self) -> None:
        from app import tools
        self.tools = tools
        tools.TOOL_SOURCES.clear()

    def tool(self):
        return {t.name: t for t in self.tools.make_tools(self.VIE)}['weather']

    @patch('app.weather.now_and_next', return_value={
        'current': {'time': '2026-11-29T14:15', 'temp': 3.0, 'kind': 'cloudy', 'precip': 0.0, 'wind': 10.0},
        'hours': [{'time': '2026-11-29T15:00', 'temp': 4.0, 'kind': 'rain', 'precip': 1.2, 'prob': 80, 'wind': 20.0}]})
    @patch('app.tools._airport_coords', return_value=(48.11, 16.57))
    def test_now_at_the_open_airport(self, coords, now) -> None:
        out = self.tool().invoke({})
        coords.assert_called_once_with('VIE')
        now.assert_called_once_with(48.11, 16.57)
        self.assertTrue(out.startswith('[open-meteo-forecast] Weather in Vienna International'))
        self.assertIn('3.0 °C, overcast', out)
        self.assertIn('15:00 4.0 °C, rain, precipitation 1.2 mm (80% chance)', out)
        self.assertEqual(self.tools.TOOL_SOURCES['open-meteo-forecast']['url'], 'https://open-meteo.com/')

    @patch('app.weather.around', return_value=[
        {'time': '2026-11-29T20:00', 'temp': 7.0, 'kind': 'showers', 'precip': 0.4, 'prob': 60, 'wind': 30.0}])
    @patch('app.weather.geocode', return_value=(51.51, -0.13))
    @patch('app.tools._airport_coords', return_value=None)
    def test_destination_at_landing_time(self, _coords, geocode, around) -> None:
        out = self.tool().invoke({'place': 'London', 'date': '29 Nov', 'time': '20:40'})
        geocode.assert_called_once_with('London')
        lat, lon, at = around.call_args.args
        self.assertEqual((lat, lon), (51.51, -0.13))
        self.assertEqual((at.month, at.day, at.hour, at.minute), (11, 29, 20, 40))
        self.assertIn('Forecast for London on', out)
        self.assertIn('rain showers', out)

    @patch('app.weather.around', return_value=[])
    @patch('app.tools._airport_coords', return_value=(48.11, 16.57))
    def test_too_far_and_unknown_place(self, _coords, _around) -> None:
        self.assertTrue(self.tool().invoke({'date': '2027-06-01', 'time': '10:00'}).startswith('NO_RELEVANT_DATA'))
        with patch('app.weather.geocode', return_value=None):
            self.assertEqual(self.tool().invoke({'place': 'Atlantis'}), 'NO_RELEVANT_DATA')

    def test_agent_may_answer_weather(self) -> None:
        from app.agent import make_prompt
        self.assertIn('weather', self.tools.TOOL_NAMES)
        self.assertIn('travel weather', make_prompt('en', 'OS652'))


if __name__ == '__main__':
    unittest.main()
