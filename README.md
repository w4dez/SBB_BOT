# SBB_BOT

Telegram bot that warns you in the morning when your train or bus is late or cancelled.

## Start it

1. Get a token from [@BotFather](https://t.me/BotFather).
2. Put it in `BOT_TOKEN` at the top of `main.py`.
3. Run:

```
pip install -r requirements.txt
python main.py
```

4. Send `/start` to your bot in Telegram. This also turns on the morning alerts.

The bot only works while `main.py` is running.

## Let GitHub run it every morning

GitHub starts the bot at 06:17 Swiss time, Monday to Friday, and stops it 100 minutes later.

1. Open the Actions tab, choose "Morning check" and press "Run workflow".
2. When it is running, send `/start` to your bot. It answers with your chat ID.
3. Open Settings > Secrets and variables > Actions and add a secret `CHAT_ID` with that number.

"Run workflow" also starts the bot for a test at any time of day. Don't run `main.py` on your computer at the same time: Telegram allows only one running copy per token.

GitHub sometimes starts late, and it turns the schedule off after 60 days without changes in the repository. You can turn it on again in the Actions tab.

## Use it

- `/now` shows your saved connections from this moment, on any day and at any time.
- Type any connection in Switzerland, for example `Cham - Lugano`. Trips with changes work too. If a station name is wrong, the bot tells you.
- Alerts come by themselves, starting 30 minutes before departure, and only when something changes.

To change your connections, edit `CONNECTIONS` at the top of `main.py`.

## Files

- `main.py`: the Telegram bot and the morning check
- `trains.py`: asks transport.opendata.ch for departures
- `search.py`: searches any connection you type
- `test_bot.py`: tests the search with good and bad input. Run `python3 test_bot.py`
- `.github/workflows/morning.yml`: tells GitHub when to run the bot
