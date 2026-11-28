"""Offline unit tests for app/avionio.py (board and flight page scrapers).

Uses built-in HTML fixtures and mocks requests.get (no network calls).

Usage:
    python eval/test_avionio.py
    python -m unittest eval/test_avionio.py
"""

import sys
import unittest
from unittest.mock import patch

import requests

sys.path.insert(0, ".")
from app import avionio  # noqa: E402


DEPARTURES_HTML = """
<table>
  <tbody>
    <tr class="tt-row tt-prev">
      <td colspan="7"><a href="#">Previous flights</a></td>
    </tr>
    <tr class="tt-row tt-child">
      <td class="tt-f"><a href='/en/flight/xx-999'>XX999</a></td>
      <td class="tt-al">Orphan Air</td>
    </tr>
    <tr class="tt-row scheduled">
      <td class="tt-t">20:40</td>
      <td class="tt-d">28 Nov</td>
      <td class="tt-i"><a href="/en/airport/ltn">LTN</a></td>
      <td class="tt-ap">London</td>
      <td class="tt-f"><a href='/en/flight/w9-5454' title='Wizz Air'>W95454</a></td>
      <td class="tt-al">Wizz Air UK</td>
      <td class="tt-s">Scheduled</td>
    </tr>
    <tr class="tt-row estimated">
      <td class="tt-t">21:15</td>
      <td class="tt-d">28 Nov</td>
      <td class="tt-i"><a href="/en/airport/vie">VIE</a></td>
      <td class="tt-ap">Z&uuml;rich &amp; Vienna</td>
      <td class="tt-f"><a href="/en/flight/os-277">OS277</a></td>
      <td class="tt-al">Austrian<span class="tt-cs">2</span></td>
      <td class="tt-s">Estimated <span>21:30</span></td>
    </tr>
    <tr class="tt-row tt-child">
      <td class="tt-t"></td>
      <td class="tt-d"></td>
      <td class="tt-i"></td>
      <td class="tt-ap"></td>
      <td class="tt-f"><a href='/en/flight/lh-6333'>LH6333</a></td>
      <td class="tt-al">Lufthansa</td>
      <td class="tt-s"></td>
    </tr>
    <tr class="tt-child">
      <td class="tt-f"><a href='/en/flight/lx-8402'>LX8402</a></td>
      <td class="tt-al">SWISS</td>
    </tr>
  </tbody>
</table>
"""

ARRIVALS_HTML = """
<table>
  <tbody>
    <tr class="tt-row landed">
      <td class="tt-t">19:00</td>
      <td class="tt-d">28 Nov</td>
      <td class="tt-i"><a href="/en/airport/ksc">ksc</a></td>
      <td class="tt-ap">Ko&scaron;ice</td>
      <td class="tt-f"><a href='/en/flight/os-742'>OS742</a></td>
      <td class="tt-al">Austrian 1</td>
      <td class="tt-s">Landed 19:12</td>
    </tr>
  </tbody>
</table>
"""


class FakeResponse:
    """Minimal stand-in for requests.Response."""

    def __init__(self, status_code: int = 200, text: str = "") -> None:
        self.status_code = status_code
        self.text = text


class TestAvionioBoard(unittest.TestCase):
    """Offline tests for avionio.get_board and fetch/cache behavior."""

    def setUp(self) -> None:
        avionio.clear_cache()

    @patch("app.avionio.requests.get")
    def test_departures_board_parsing(self, mock_get) -> None:
        mock_get.return_value = FakeResponse(200, DEPARTURES_HTML)

        result = avionio.get_board("KSC", "departures")

        self.assertIsNotNone(result)
        self.assertEqual(result["airport"], "KSC")
        self.assertEqual(result["board"], "departures")
        self.assertEqual(
            result["source_url"],
            "https://www.avionio.com/widget/en/ksc/departures",
        )

        # Previous flights row and orphan tt-child row must be skipped;
        # the two tt-child rows under OS277 must not become top-level flights.
        flights = result["flights"]
        self.assertEqual(len(flights), 2)

        first = flights[0]
        self.assertEqual(first["time"], "20:40")
        self.assertEqual(first["date"], "28 Nov")
        self.assertEqual(first["airport_iata"], "LTN")
        self.assertEqual(first["city"], "London")
        self.assertEqual(first["flight"], "W95454")
        self.assertEqual(first["flight_slug"], "w9-5454")
        self.assertEqual(
            first["flight_url"], "https://www.avionio.com/en/flight/w9-5454"
        )
        self.assertEqual(first["airline"], "Wizz Air UK")
        self.assertEqual(first["status"], "Scheduled")
        self.assertEqual(first["codeshares"], [])

        second = flights[1]
        self.assertEqual(second["city"], "Zürich & Vienna")
        self.assertEqual(second["flight"], "OS277")
        self.assertEqual(second["flight_slug"], "os-277")
        self.assertEqual(second["airline"], "Austrian")
        self.assertEqual(second["status"], "Estimated 21:30")
        self.assertEqual(
            second["codeshares"],
            [
                {
                    "flight": "LH6333",
                    "flight_slug": "lh-6333",
                    "airline": "Lufthansa",
                },
                {
                    "flight": "LX8402",
                    "flight_slug": "lx-8402",
                    "airline": "SWISS",
                },
            ],
        )

    @patch("app.avionio.requests.get")
    def test_arrivals_board_and_case_insensitive_inputs(self, mock_get) -> None:
        mock_get.return_value = FakeResponse(200, ARRIVALS_HTML)

        result = avionio.get_board(" vie ", "ARRIVALS")

        self.assertIsNotNone(result)
        self.assertEqual(result["airport"], "VIE")
        self.assertEqual(result["board"], "arrivals")
        self.assertEqual(
            result["source_url"],
            "https://www.avionio.com/widget/en/vie/arrivals",
        )
        flight = result["flights"][0]
        self.assertEqual(flight["airport_iata"], "KSC")
        self.assertEqual(flight["city"], "Košice")
        self.assertEqual(flight["airline"], "Austrian")
        self.assertEqual(flight["status"], "Landed 19:12")

    @patch("app.avionio.requests.get")
    def test_request_headers_timeout_and_no_query_string(self, mock_get) -> None:
        mock_get.return_value = FakeResponse(200, DEPARTURES_HTML)

        avionio.get_board("KSC", "departures")

        mock_get.assert_called_once_with(
            "https://www.avionio.com/widget/en/ksc/departures",
            headers={"User-Agent": avionio.USER_AGENT},
            timeout=10,
        )
        called_url = mock_get.call_args.args[0]
        self.assertNotIn("?", called_url)

    @patch("app.avionio.time.time")
    @patch("app.avionio.requests.get")
    def test_in_memory_cache_and_ttl(self, mock_get, mock_time) -> None:
        mock_get.return_value = FakeResponse(200, DEPARTURES_HTML)
        mock_time.return_value = 1000.0

        first = avionio.get_board("KSC", "departures")
        mock_time.return_value = 1060.0  # 60s later -> still cached
        second = avionio.get_board("KSC", "departures")

        self.assertEqual(first, second)
        self.assertEqual(mock_get.call_count, 1)

        mock_time.return_value = 1121.0  # > 120s -> cache expired
        avionio.get_board("KSC", "departures")
        self.assertEqual(mock_get.call_count, 2)

    @patch("app.avionio.requests.get")
    def test_network_error_returns_none(self, mock_get) -> None:
        mock_get.side_effect = requests.Timeout("timed out")
        self.assertIsNone(avionio.get_board("KSC", "departures"))

        mock_get.side_effect = requests.ConnectionError("offline")
        self.assertIsNone(avionio.get_board("KSC", "arrivals"))

    @patch("app.avionio.requests.get")
    def test_non_200_status_returns_none(self, mock_get) -> None:
        mock_get.return_value = FakeResponse(404, "Not found")
        self.assertIsNone(avionio.get_board("KSC", "departures"))

        mock_get.return_value = FakeResponse(500, "Server error")
        self.assertIsNone(avionio.get_board("KSC", "departures"))
        self.assertEqual(mock_get.call_count, 2)

    @patch("app.avionio.requests.get")
    def test_invalid_arguments_return_none_without_network(self, mock_get) -> None:
        for bad_iata in ("", "KS", "LZKZ", "KSC?a=1", "123", None):
            self.assertIsNone(avionio.get_board(bad_iata, "departures"))

        for bad_board in ("", "delayed", "departures?x=1", None):
            self.assertIsNone(avionio.get_board("KSC", bad_board))

        mock_get.assert_not_called()

    @patch("app.avionio.requests.get")
    def test_unparseable_html_returns_none(self, mock_get) -> None:
        mock_get.return_value = FakeResponse(200, "<html><body>Empty</body></html>")
        self.assertIsNone(avionio.get_board("KSC", "departures"))

        avionio.clear_cache()
        mock_get.return_value = FakeResponse(200, "")
        self.assertIsNone(avionio.get_board("KSC", "departures"))

    @patch("app.avionio.requests.get")
    def test_fetch_blocks_urls_with_question_mark(self, mock_get) -> None:
        self.assertIsNone(
            avionio._fetch("https://www.avionio.com/widget/en/ksc/departures?foo=1")
        )
        mock_get.assert_not_called()


FLIGHT_FULL_HTML = """
<html><body><main>
  <h1>Live status: Flight IB795 Iberia <nobr>28 Nov 2026</nobr></h1>
  <div id="flight">
    <div class="card card-section">
      <h2>IB795</h2>
      <p class="sc sbg landed">Landed 18:58</p>
      <p>Iberia</p>
    </div>
    <div class="card details">
      <p class="color-grey">Departure</p>
      <h2 class="h1"><a href="/en/airport/mad/departures">MAD &bull; Madrid</a></h2>
      <p>Madrid Barajas Adolfo Suarez Airport</p>
      <a href="#">Flights Madrid &rarr; Vienna</a>
      <p>Scheduled</p><p>16:00</p><p>28 Nov</p>
      <p>Departed</p><p>16:27</p><p>28 Nov</p>
      <div><p>4</p><p>Terminal</p></div>
      <div><p>H27</p><p>Gate</p></div>
      <div><p>850 - 859</p><p>Check-in</p></div>
    </div>
    <div class="card details">
      <p class="color-grey">Arrival</p>
      <h2 class="h1"><a href="/en/airport/vie/arrivals">VIE &bull; Vienna</a></h2>
      <p>Vienna Schwechat International Airport</p>
      <p>Scheduled</p><p>19:05</p><p>28 Nov</p>
      <p>Landed</p><p>18:58</p><p>28 Nov</p>
      <div><p>3</p><p>Terminal</p></div>
      <div><p>C34</p><p>Gate</p></div>
      <div><p>10</p><p>Baggage</p></div>
    </div>
  </div>
  <h2>Flight history for IB795 Iberia</h2>
  <p>28 Nov 2026 16:00 MAD Madrid 19:05 VIE Vienna Landed 18:58</p>
</main></body></html>
"""

FLIGHT_SPARSE_HTML = """
<html><body><main>
  <h1>Live status: Flight W95454 Wizz Air UK <nobr>28 Nov 2026</nobr></h1>
  <div id="flight">
    <div class="card card-section">
      <h2>W95454</h2>
      <p class="sc sbg estimated">Estimated 21:17</p>
      <p>Wizz Air UK</p>
    </div>
    <div class="card details">
      <p class="color-grey">Departure</p>
      <h2 class="h1"><a href="/en/airport/ksc/departures">KSC &bull; Ko&scaron;ice</a></h2>
      <p>Kosice Airport</p>
      <p>Scheduled</p><p>20:40</p><p>28 Nov</p>
      <p>Estimated</p><p>21:17</p><p>28 Nov</p>
      <div><p>--</p><p>Terminal</p></div>
      <div><p>--</p><p>Gate</p></div>
      <div><p>--</p><p>Check-in</p></div>
    </div>
    <div class="card details">
      <p class="color-grey">Arrival</p>
      <h2 class="h1"><a href="/en/airport/ltn/arrivals">LTN &bull; London</a></h2>
      <p>London Luton Airport</p>
      <p>Scheduled</p><p>22:25</p><p>28 Nov</p>
      <p>Estimated</p><p>--:--</p>
      <div><p>--</p><p>Terminal</p></div>
      <div><p>--</p><p>Gate</p></div>
      <div><p>--</p><p>Baggage</p></div>
    </div>
  </div>
</main></body></html>
"""


class TestAvionioFlight(unittest.TestCase):
    """Offline tests for avionio.get_flight (Step b)."""

    def setUp(self) -> None:
        avionio.clear_cache()

    @patch("app.avionio.requests.get")
    def test_full_flight_page_parsing(self, mock_get) -> None:
        mock_get.return_value = FakeResponse(200, FLIGHT_FULL_HTML)

        result = avionio.get_flight("ib-795")

        self.assertIsNotNone(result)
        self.assertEqual(result["flight"], "IB795")
        self.assertEqual(result["flight_slug"], "ib-795")
        self.assertEqual(result["airline"], "Iberia")
        self.assertEqual(result["status"], "Landed 18:58")
        self.assertEqual(result["date"], "28 Nov 2026")
        self.assertEqual(
            result["source_url"], "https://www.avionio.com/en/flight/ib-795"
        )

        self.assertEqual(
            result["departure"],
            {
                "airport": "MAD",
                "city": "Madrid",
                "scheduled_time": "16:00",
                "scheduled_date": "28 Nov",
                "status": "Departed",
                "actual_time": "16:27",
                "actual_date": "28 Nov",
                "terminal": "4",
                "gate": "H27",
                "checkin": "850 - 859",
            },
        )
        self.assertEqual(
            result["arrival"],
            {
                "airport": "VIE",
                "city": "Vienna",
                "scheduled_time": "19:05",
                "scheduled_date": "28 Nov",
                "status": "Landed",
                "actual_time": "18:58",
                "actual_date": "28 Nov",
                "terminal": "3",
                "gate": "C34",
                "baggage": "10",
            },
        )

    @patch("app.avionio.requests.get")
    def test_unpublished_placeholders_become_none(self, mock_get) -> None:
        mock_get.return_value = FakeResponse(200, FLIGHT_SPARSE_HTML)

        result = avionio.get_flight("W95454")

        self.assertIsNotNone(result)
        self.assertEqual(result["flight"], "W95454")
        self.assertEqual(result["flight_slug"], "w9-5454")
        self.assertEqual(result["airline"], "Wizz Air UK")
        self.assertEqual(result["status"], "Estimated 21:17")

        dep = result["departure"]
        self.assertEqual(dep["airport"], "KSC")
        self.assertEqual(dep["city"], "Košice")
        self.assertEqual(dep["scheduled_time"], "20:40")
        self.assertEqual(dep["actual_time"], "21:17")
        self.assertIsNone(dep["terminal"])
        self.assertIsNone(dep["gate"])
        self.assertIsNone(dep["checkin"])

        arr = result["arrival"]
        self.assertEqual(arr["airport"], "LTN")
        self.assertEqual(arr["city"], "London")
        self.assertEqual(arr["scheduled_time"], "22:25")
        self.assertIsNone(arr["actual_time"])
        self.assertIsNone(arr["actual_date"])
        self.assertIsNone(arr["terminal"])
        self.assertIsNone(arr["gate"])
        self.assertIsNone(arr["baggage"])

    @patch("app.avionio.requests.get")
    def test_flight_slug_normalization(self, mock_get) -> None:
        mock_get.return_value = FakeResponse(200, FLIGHT_SPARSE_HTML)

        cases = [
            ("w9-5454", "https://www.avionio.com/en/flight/w9-5454"),
            ("W95454", "https://www.avionio.com/en/flight/w9-5454"),
            ("OS 277", "https://www.avionio.com/en/flight/os-277"),
            (" 3O123 ", "https://www.avionio.com/en/flight/3o-123"),
        ]
        for raw_input, expected_url in cases:
            avionio.clear_cache()
            mock_get.reset_mock()
            avionio.get_flight(raw_input)
            mock_get.assert_called_once_with(
                expected_url,
                headers={"User-Agent": avionio.USER_AGENT},
                timeout=10,
            )

    @patch("app.avionio.requests.get")
    def test_invalid_flight_inputs_return_none_without_network(self, mock_get) -> None:
        for bad in ("", "12345", "ABCDEF", "w9-5454?foo=1", "../etc", None):
            self.assertIsNone(avionio.get_flight(bad))
        mock_get.assert_not_called()

    @patch("app.avionio.requests.get")
    def test_unparseable_and_network_errors_return_none(self, mock_get) -> None:
        mock_get.return_value = FakeResponse(200, "<html><body>No main</body></html>")
        self.assertIsNone(avionio.get_flight("os-277"))

        avionio.clear_cache()
        mock_get.return_value = FakeResponse(
            200, "<html><body><main>Unexpected page layout</main></body></html>"
        )
        self.assertIsNone(avionio.get_flight("os-277"))

        avionio.clear_cache()
        mock_get.side_effect = requests.ConnectionError("offline")
        self.assertIsNone(avionio.get_flight("os-277"))


if __name__ == "__main__":
    unittest.main()
