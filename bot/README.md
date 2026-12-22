# TripleTP bot

An asynchronous trading bot for LINK/USDT on MEXC spot (via `ccxt.pro`
websockets). It runs the same indicator and trade management as backtest
"Run 165": ATR(14) x 2 initial stop, three take-profit legs at 1R / 2R / 3R
(40 / 30 / 30 %), and a 0.5R trailing stop once TP1 is hit. Risk per trade is
2 % of the balance. Optional Telegram notifications and commands.

> **No proven edge.** In a month of paper trading (Jan-Feb 2026) this strategy
> lost about -0.07 R per trade, and with realistic next-bar fills none of the
> 216 backtested configurations was profitable. See
> `../docs/forward-vs-backtest.md`. This code is published as an engineering
> example, not as a strategy to run with money.

## Setup

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # then edit .env
```

The indicator is loaded from `indicator.py` next to `bot.py`, or from the path
in the `SWEEP_INDICATOR_PATH` environment variable.

## Paper mode (default)

```bash
python bot.py --paper-balance 1000
```

Paper mode is a dry run: it reads live market data but places **no orders**.
API keys can stay empty.

## Live mode

```bash
python bot.py --live
```

`--live` places real orders with the API keys from `.env`. Do not use it unless
you understand the code and accept losing the money in the account.

## Telegram (optional)

Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` in `.env`. Commands:
`/positions`, `/pnl`, `/status`. The bot also sends notifications for entries,
take-profit fills, stops, closes and daily P&L.

## Output

- `bot.log` and `runs/run_<timestamp>/` (recorded candles, trades) are written
  next to `bot.py`.

## Never commit `.env`

`.env` holds your exchange keys and Telegram token. It is listed in
`.gitignore`; keep it that way. Use API keys without withdrawal rights.
