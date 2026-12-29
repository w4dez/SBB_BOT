import asyncio
from datetime import datetime

import aiohttp
import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

import train_status
from train_status import TrainNotFoundError, TransportApiError, get_train_status

PLANNED = datetime(2026, 12, 30, 7, 30)


def journey(time="07:30", delay=0, cancelled=False, to="Luzern"):
    return {
        "stop": {"departure": f"2026-12-30T{time}:00+0100", "delay": delay},
        "category": "IR",
        "number": "75",
        "to": to,
        "cancelled": cancelled,
        "passList": [
            {"station": {"name": "Zug"}},
            {"station": {"name": "Rotkreuz"}},
            {"station": {"name": to}},
        ],
    }


def look_up(monkeypatch, *journeys, destination="Luzern", status=200, body=None):
    """Run a lookup against a local stand-in for the API."""
    requests = []

    async def stationboard(request):
        requests.append(request.query)
        if body is not None:
            return web.Response(status=status, text=body, content_type="application/json")
        return web.json_response(
            {"station": {"name": "Zug"}, "stationboard": list(journeys)},
            status=status,
        )

    async def run():
        app = web.Application()
        app.router.add_get("/v1/stationboard", stationboard)
        async with TestServer(app) as server, aiohttp.ClientSession() as session:
            monkeypatch.setattr(
                train_status, "API_URL", str(server.make_url("/v1/stationboard"))
            )
            return await get_train_status(session, "Zug", destination, PLANNED)

    return asyncio.run(run()), requests


def test_on_time(monkeypatch):
    status, requests = look_up(monkeypatch, journey())
    assert status.delay_minutes == 0
    assert not status.cancelled
    assert status.planned == status.expected
    assert f"{status.planned:%H:%M}" == "07:30"
    assert requests[0]["showCancelled"] == "1"
    assert requests[0]["datetime"] == "2026-12-30 07:27"


def test_delayed(monkeypatch):
    status, _ = look_up(monkeypatch, journey(delay=6))
    assert status.delay_minutes == 6
    assert f"{status.planned:%H:%M}" == "07:30"
    assert f"{status.expected:%H:%M}" == "07:36"


def test_cancelled(monkeypatch):
    status, _ = look_up(monkeypatch, journey(delay=None, cancelled=True))
    assert status.cancelled
    assert status.delay_minutes is None


def test_destination_can_be_a_stop_on_the_way(monkeypatch):
    status, _ = look_up(monkeypatch, journey(), destination="rotkreuz")
    assert status.destination == "Luzern"


def test_picks_the_closest_departure(monkeypatch):
    status, _ = look_up(monkeypatch, journey("07:28"), journey("07:31"))
    assert f"{status.planned:%H:%M}" == "07:31"


@pytest.mark.parametrize(
    "journeys", [[], [journey("07:34")], [journey(to="Basel SBB")]]
)
def test_not_found(monkeypatch, journeys):
    with pytest.raises(TrainNotFoundError):
        look_up(monkeypatch, *journeys)


def test_unknown_station(monkeypatch):
    with pytest.raises(TrainNotFoundError, match="station"):
        look_up(monkeypatch, body='{"station": null, "stationboard": []}')


@pytest.mark.parametrize(
    "status, body", [(500, "{}"), (200, "{}"), (200, "[]")]
)
def test_unusable_answer(monkeypatch, status, body):
    with pytest.raises(TransportApiError):
        look_up(monkeypatch, status=status, body=body)


def test_no_connection(monkeypatch):
    monkeypatch.setattr(train_status, "API_URL", "http://127.0.0.1:1/")

    async def run():
        async with aiohttp.ClientSession() as session:
            await get_train_status(session, "Zug", "Luzern", PLANNED)

    with pytest.raises(TransportApiError):
        asyncio.run(run())


def test_not_json(monkeypatch):
    with pytest.raises(TransportApiError):
        look_up(monkeypatch, body="<html>")
