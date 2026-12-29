"""Look up whether a train is on time, delayed or cancelled.

Uses the free timetable API at https://transport.opendata.ch (no key needed).
"""

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import aiohttp

API_URL = "https://transport.opendata.ch/v1/stationboard"
SWISS_TIME = ZoneInfo("Europe/Zurich")
MATCH_WINDOW = timedelta(minutes=3)
BOARD_LIMIT = 100
TIMEOUT = aiohttp.ClientTimeout(total=15)


class TransportApiError(Exception):
    """The API could not be reached or sent an answer we cannot use."""


class TrainNotFoundError(Exception):
    """The API answered, but knows no such station or departure."""


@dataclass(frozen=True)
class TrainStatus:
    train: str
    station: str
    destination: str
    planned: datetime
    delay_minutes: int | None  # None: the API has no live data for this train
    cancelled: bool

    @property
    def expected(self) -> datetime:
        return self.planned + timedelta(minutes=self.delay_minutes or 0)


async def get_train_status(
    session: aiohttp.ClientSession,
    station: str,
    destination: str,
    planned: datetime,
) -> TrainStatus:
    """Return the state of the train leaving `station` at about `planned`.

    `destination` may be the last stop or any stop on the way. A `planned`
    without a timezone is read as Swiss time.

    Raises TransportApiError or TrainNotFoundError.
    """
    if planned.tzinfo is None:
        planned = planned.replace(tzinfo=SWISS_TIME)
    planned = planned.astimezone(SWISS_TIME)

    board = await _fetch_board(session, station, planned - MATCH_WINDOW)
    try:
        return _find_train(board, destination, planned)
    except (KeyError, TypeError, ValueError, AttributeError) as error:
        raise TransportApiError(f"Unexpected answer from the API: {error!r}") from error


async def _fetch_board(
    session: aiohttp.ClientSession, station: str, start: datetime
) -> dict:
    params = {
        "station": station,
        "datetime": start.strftime("%Y-%m-%d %H:%M"),
        "limit": str(BOARD_LIMIT),
        # Without this the API silently leaves cancelled trains out.
        "showCancelled": "1",
    }
    try:
        async with session.get(API_URL, params=params, timeout=TIMEOUT) as response:
            response.raise_for_status()
            return await response.json()
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError) as error:
        raise TransportApiError(f"Could not load departures: {error!r}") from error


def _find_train(board: dict, destination: str, planned: datetime) -> TrainStatus:
    if board["station"] is None:
        raise TrainNotFoundError("The API does not know this station")

    matches = []
    for journey in board["stationboard"]:
        departure = datetime.fromisoformat(journey["stop"]["departure"])
        difference = abs(departure - planned)
        if difference <= MATCH_WINDOW and _goes_to(journey, destination):
            matches.append((difference, departure, journey))

    if not matches:
        raise TrainNotFoundError(
            f"No train to {destination} at about {planned:%H:%M} on {planned:%d.%m.%Y}"
        )

    _, departure, journey = min(matches, key=lambda match: match[0])
    return TrainStatus(
        train=f"{journey['category']} {journey['number']}",
        station=board["station"]["name"],
        destination=journey["to"],
        planned=departure.astimezone(SWISS_TIME),
        delay_minutes=journey["stop"].get("delay"),
        cancelled=bool(journey.get("cancelled")),
    )


def _goes_to(journey: dict, destination: str) -> bool:
    stops = [journey["to"]]
    # The first passList entry is the departure station itself.
    for stop in (journey.get("passList") or [])[1:]:
        stops.append((stop.get("station") or {}).get("name"))
    wanted = destination.strip().casefold()
    return any(name and name.casefold() == wanted for name in stops)
