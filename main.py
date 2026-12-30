import asyncio
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.types import KeyboardButton, Message, ReplyKeyboardMarkup
from dotenv import load_dotenv

from trains import describe, find_station, get_departures

# ---------- Settings: change these to fit your week ----------

# Days: 0 = Monday, 1 = Tuesday, 2 = Wednesday, 3 = Thursday, 4 = Friday
CONNECTIONS = [
    {"from": "Cham Alpenblick", "to": "Zug", "time": "07:30", "days": [1, 4]},
    {"from": "Cham, Bahnhof", "to": "Rotkreuz, Forren", "time": "07:33", "days": [0, 2, 3]},
]
START_CHECKING = timedelta(minutes=30)  # how long before departure
CHECK_EVERY = 60  # seconds

# -------------------------------------------------------------

SWISS_TIME = ZoneInfo("Europe/Zurich")
CHATS_FILE = Path(__file__).with_name("chats.txt")  # who gets the morning alerts

HELP = (
    "I watch your morning connections and write to you if one is late or cancelled.\n\n"
    "/now - today's connection, from this moment\n"
    "Or type any connection, for example: Cham - Luzern"
)

dp = Dispatcher()


def load_chats():
    chats = []
    if CHATS_FILE.exists():
        chats = CHATS_FILE.read_text().split()
    # On GitHub no file is kept between runs, so your chat comes from a setting there
    chat_id = os.getenv("CHAT_ID")
    if chat_id and chat_id not in chats:
        chats.append(chat_id)
    return chats


async def next_departures(start, end):
    """Text with the next 3 departures from now."""
    now = datetime.now(SWISS_TIME)
    try:
        # to_thread keeps the bot responsive while we wait for the timetable
        departures = await asyncio.to_thread(get_departures, start, end, now)
    except Exception as error:
        print("Timetable problem:", error)
        return "I can't reach the timetable right now. Please try again in a minute."

    if not departures:
        return f"{start} → {end}\nNo direct train or bus found soon."
    lines = [describe(departure) for departure in departures[:3]]
    return f"{start} → {end}\n" + "\n".join(lines)


# ---------- Messages from the user ----------

@dp.message(Command("start"))
async def handle_start(message: Message):
    chat_id = str(message.chat.id)
    chats = load_chats()
    if chat_id not in chats:
        CHATS_FILE.write_text("\n".join(chats + [chat_id]))

    # One button for each saved connection
    buttons = [[KeyboardButton(text="/now")]]
    for connection in CONNECTIONS:
        buttons.append([KeyboardButton(text=f"{connection['from']} - {connection['to']}")])
    keyboard = ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)
    await message.answer(f"{HELP}\n\nYour chat ID: {chat_id}", reply_markup=keyboard)


@dp.message(Command("now"))
async def handle_now(message: Message):
    today = datetime.now(SWISS_TIME).weekday()
    todays = [c for c in CONNECTIONS if today in c["days"]]
    # Nothing planned today (weekend)? Then show all of them.
    for connection in todays or CONNECTIONS:
        await message.answer(await next_departures(connection["from"], connection["to"]))


@dp.message(F.text.contains(" - "))
async def handle_connection(message: Message):
    start_text, end_text = message.text.split(" - ", 1)
    try:
        start = await asyncio.to_thread(find_station, start_text)
        end = await asyncio.to_thread(find_station, end_text)
    except Exception as error:
        print("Timetable problem:", error)
        await message.answer("I can't reach the timetable right now. Please try again in a minute.")
        return

    if start is None or end is None:
        await message.answer("I don't know one of these stations. Please check the spelling.")
        return
    await message.answer(await next_departures(start, end))


@dp.message()
async def handle_other(message: Message):
    await message.answer(HELP)


# ---------- Morning check ----------

async def check_connection(bot, connection, now, last_seen):
    """Send an alert if this connection is late or cancelled and that is news."""
    if now.weekday() not in connection["days"]:
        return
    hour, minute = connection["time"].split(":")
    planned = now.replace(hour=int(hour), minute=int(minute), second=0, microsecond=0)

    # last_seen remembers the last status, so the same alert is not sent twice
    key = (connection["from"], connection["to"], planned)
    last_delay, last_text = last_seen.get(key, (0, None))
    if not planned - START_CHECKING <= now <= planned + timedelta(minutes=last_delay):
        return

    departures = await asyncio.to_thread(
        get_departures, connection["from"], connection["to"], planned
    )
    for departure in departures:
        if departure["time"] != planned:
            continue
        if departure["delay"] is None and not departure["cancelled"]:
            return  # no live data, so nothing new to say

        text = describe(departure)
        is_problem = departure["cancelled"] or departure["delay"] > 0
        # Also write when a problem is over (last_text is set, train is on time again)
        if text != last_text and (is_problem or last_text):
            for chat_id in load_chats():
                await bot.send_message(chat_id, f"{connection['from']} → {connection['to']}\n{text}")
            last_seen[key] = (departure["delay"] or 0, text)
        return
    print(f"No {connection['time']} departure found from {connection['from']}")


async def morning_check(bot):
    last_seen = {}
    while True:
        for connection in CONNECTIONS:
            try:
                await check_connection(bot, connection, datetime.now(SWISS_TIME), last_seen)
            except Exception as error:  # e.g. no internet: try again next minute
                print("Check failed:", error)
        await asyncio.sleep(CHECK_EVERY)


async def main():
    load_dotenv()  # reads the .env file
    token = os.getenv("BOT_TOKEN")
    if not token:
        sys.exit("BOT_TOKEN is missing. See 'Start it' in README.md.")
    bot = Bot(token=token)
    checker = asyncio.create_task(morning_check(bot))
    await dp.start_polling(bot)
    checker.cancel()


if __name__ == "__main__":
    asyncio.run(main())
