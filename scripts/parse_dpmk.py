"""DPMK timetable (open data Košice, CC BY 4.0) -> data/transport.json

Input:  the dataset "Cestovný poriadok MHD" from opendata.kosice.sk, unzipped to data/raw/dpmk/
        (CSV files in the Czech/Slovak JDF format: stops, lines, trips, stop times, day codes)
Output: data/transport.json with departures from the airport stop, e.g.
        {"workday": [{"time": "05:12", "line": "23", "to": "Staničné námestie"}, ...],
         "saturday": [...], "sunday_holiday": [...]}

Usage:  python scripts/parse_dpmk.py

TODO 1: find the airport stop id in the stops file (name contains "Letisko")
TODO 2: find all trips that stop there (stop times file) and their departure time at that stop
TODO 3: for each trip: line number, final stop (direction), and which days it runs (day codes)
TODO 4: group into workday / saturday / sunday_holiday, sort by time, write the JSON
"""


def main() -> None:
    raise NotImplementedError('See TODOs above')


if __name__ == '__main__':
    main()
