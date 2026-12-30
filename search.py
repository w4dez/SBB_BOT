"""Searches any connection in Switzerland: text in, answer text out."""

import re
import unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from trains import API, describe, get_departures

SWISS_TIME = ZoneInfo("Europe/Zurich")
HOW_TO = "Please write it like this: Cham - Luzern"


def get_words(text):
    """'Zürich, Bahnhof' becomes ['zurich', 'bahnhof'], so small differences don't matter."""
    text = unicodedata.normalize("NFKD", text.lower())  # splits ü into u and two dots
    text = "".join(letter for letter in text if not unicodedata.combining(letter))
    return re.findall(r"[a-z0-9]+", text)


def find_swiss_station(text):
    """Return (station name, None), or (None, message for the user) if there is no match."""
    answer = requests.get(
        f"{API}/locations", params={"query": text, "type": "station"}, timeout=15
    )
    answer.raise_for_status()
    # The numbers of Swiss stations start with 85
    names = [
        station["name"]
        for station in answer.json()["stations"]
        if (station["id"] or "").startswith("85")
    ]

    # The timetable also returns names that are only similar (Berlin finds Berlingen),
    # so check that the name really starts with the words the user typed.
    words = get_words(text)
    if words and names and get_words(names[0])[: len(words)] == words:
        return names[0], None

    problem = f'There is no Swiss station called "{text}".'
    if names:
        problem += "\nDid you mean: " + " / ".join(names[:3]) + "?"
    return None, problem + "\nPlease check the name and try again."


def get_trips(start, end, now):
    """Return the next 3 trips. Changing trains is allowed."""
    answer = requests.get(
        f"{API}/connections",
        params={
            "from": start,
            "to": end,
            "date": now.strftime("%Y-%m-%d"),
            "time": now.strftime("%H:%M"),
            "limit": 3,
        },
        timeout=15,
    )
    answer.raise_for_status()

    trips = []
    for connection in answer.json()["connections"]:
        trains = []
        for section in connection["sections"]:
            train = section["journey"]
            if train is None:  # this part is a walk
                continue
            departure = section["departure"]
            trains.append(
                {
                    "name": f"{train['category']} {train['number']} from {departure['station']['name']}",
                    "time": datetime.fromisoformat(departure["departure"]),
                    "delay": departure["delay"],
                    "cancelled": False,
                }
            )
        if trains:
            arrival = datetime.fromisoformat(connection["to"]["arrival"])
            trips.append({"trains": trains, "arrival": arrival})
    return trips


def search(text):
    """Answer a message like 'Cham - Luzern'."""
    # Phones sometimes write a long dash
    text = text.replace("–", "-").replace("—", "-")
    if " - " not in text or len(text) > 100:
        return HOW_TO
    start_text, end_text = text.split(" - ", 1)
    start_text, end_text = start_text.strip(), end_text.strip()
    if not start_text or not end_text:
        return HOW_TO

    start, start_problem = find_swiss_station(start_text)
    end, end_problem = find_swiss_station(end_text)
    if start_problem or end_problem:
        return "\n\n".join(problem for problem in [start_problem, end_problem] if problem)
    if start == end:
        return "Start and destination are the same station."

    now = datetime.now(SWISS_TIME)
    trips = get_trips(start, end, now)
    if not trips:
        return f"{start} → {end}\nNo connection found."

    parts = [f"{start} → {end}"]
    # The trip search leaves cancelled trains out, so add the direct ones here
    for departure in get_departures(start, end, now):
        if departure["cancelled"] and departure["time"] <= trips[-1]["trains"][0]["time"]:
            parts.append(describe(departure))
    for trip in trips:
        lines = [describe(train) for train in trip["trains"]]
        lines.append(f"Planned arrival {trip['arrival']:%H:%M}")
        parts.append("\n".join(lines))
    return "\n\n".join(parts)
