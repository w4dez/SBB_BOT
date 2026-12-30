"""Asks the free Swiss timetable (transport.opendata.ch) for departures."""

from datetime import datetime

import requests

API = "https://transport.opendata.ch/v1"


def find_station(text):
    """Turn what the user typed into the official station name, or None."""
    answer = requests.get(
        f"{API}/locations", params={"query": text, "type": "station"}, timeout=15
    )
    answer.raise_for_status()
    stations = answer.json()["stations"]
    if not stations:
        return None
    return stations[0]["name"]


def get_departures(start, end, when):
    """Return the direct trains and buses from start to end, beginning at `when`."""
    answer = requests.get(
        f"{API}/stationboard",
        params={
            "station": start,
            "datetime": when.strftime("%Y-%m-%d %H:%M"),
            "limit": 100,
            "showCancelled": 1,  # without this, cancelled trains are missing
        },
        timeout=15,
    )
    answer.raise_for_status()

    departures = []
    for train in answer.json()["stationboard"]:
        # passList holds every stop of the train. The first one is our own station.
        stops = [stop["station"]["name"] for stop in train["passList"][1:]]
        if end in stops:
            departures.append(
                {
                    "name": f"{train['category']} {train['number']}",
                    "time": datetime.fromisoformat(train["stop"]["departure"]),
                    "delay": train["stop"]["delay"],  # None = no live data
                    "cancelled": bool(train.get("cancelled")),
                }
            )
    return departures


def describe(departure):
    """Make one readable line, for example: 07:30 S 1: 4 min late"""
    line = f"{departure['time']:%H:%M} {departure['name']}: "
    if departure["cancelled"]:
        return line + "❌ CANCELLED"
    if departure["delay"] is None:
        return line + "no live data yet"
    if departure["delay"] > 0:
        return line + f"⚠️ {departure['delay']} min late"
    return line + "✅ on time"
