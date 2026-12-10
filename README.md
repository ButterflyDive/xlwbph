> 📊 **free trading signals — daily picks** · [daily picks](https://194-242-56-10.sslip.io/m/gh)

# Trade Journal Alert Bot

Telegram bot for a conservative trading setup journal, reasoning checklist, R statistics, and price alerts near entry levels.

## MVP Features

- `/newsetup` creates an interactive setup journal with an 8-point checklist.
- `/alert SYMBOL TARGET TOLERANCE_PERCENT DIRECTION note` creates a price alert near entry.
- `/alerts` shows active alerts.
- `/cancelalert ID` cancels an alert.
- `/recent` shows the latest setups.
- `/close ID RESULT_R` closes a setup with the R result.
- `/stats` shows win rate, net R, and avg R.

This bot does not provide buy/sell signals and does not require an exchange API key. The price feed uses the public Binance ticker.

## Env

Do not commit the bot token. Set the environment variables in Railway:

```text
BOT_TOKEN=<telegram-bot-token>
ACCESS_MODE=owner|public
DATABASE_PATH=tradebot.sqlite
DATABASE_URL=<postgres-url-if-using-postgres>
ALERT_POLL_SECONDS=45
OWNER_USER_ID=<telegram user id, required only when ACCESS_MODE=owner>
```

Access modes:

- `ACCESS_MODE=owner`: the bot only responds to `OWNER_USER_ID`.
- `ACCESS_MODE=public`: any Telegram user can try the bot. Data is still separated by `user_id`.

## Local run

```bash
uv sync
BOT_TOKEN=... uv run python -m app.main
```

## Railway

Deploy as a worker service with this start command:

```bash
python -m app.main
```

Note: for long-term production, use PostgreSQL via `DATABASE_URL`. SQLite is only a local/dev fallback.

---

### 📡 Daily signals

- free trading signals — daily picks → https://194-242-56-10.sslip.io/m/gh
- [Get the picks →](https://194-242-56-10.sslip.io/m/gh)
