# SBB_BOT

Telegram bot that warns you in the morning when your train or bus is late or cancelled.

## Start it

1. Get a token from [@BotFather](https://t.me/BotFather).
2. Copy `.env.example` to `.env` and put your token in it. Never upload `.env`.
3. Run:

```
pip install -r requirements.txt
python main.py
```

4. Send `/start` to your bot in Telegram. This also turns on the morning alerts.

The bot only works while `main.py` is running.

## Use it

- `/now` shows today's connection from this moment. Works at any time of day. On days without a connection it shows all of them.
- Type any direct connection, for example `Cham - Luzern`.
- Alerts come by themselves, starting 30 minutes before departure, and only when something changes.

To change your connections, edit `CONNECTIONS` at the top of `main.py`.

## Files

- `main.py`: the Telegram bot and the morning check
- `trains.py`: asks transport.opendata.ch for departures
