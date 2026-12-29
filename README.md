# trading-backtest-engine

A parameter-sweep backtester for a crypto trading bot, and the story of how a comparison with the bot's own paper-trading log showed that the backtest's edge was a look-ahead bug.

![Cumulative R: backtest with the old fill rule vs next-bar fills vs the paper bot](docs/img/equity.png)

## The short version

The sweep reported **+0.334 R per trade** for the best configuration. The same strategy, running as a paper bot on live candles for a month, lost **-0.068 R per trade**.

The cause: the engine filled each trade at the open of the bar whose *close* produced the signal, so every entry used a price from before the information existed. With fills moved to the next bar's open, the engine lands within the parity test's tolerance of the paper bot (expectancy within 0.10 R, win rate within 6 points; trade counts differ, see [audit notes](docs/audit-notes.md)), and in a full sweep during the investigation **none of the 216 exit configurations stayed positive** on that month of data.

| Same strategy, same candles (Run 165, 20 Jan – 20 Feb 2026) | Trades | R per trade | Total |
|---|---|---|---|
| Backtest, old fill rule | 252 | +0.334 | +84.2 R |
| Backtest, next-bar fill | 252 | -0.015 | -3.9 R |
| Paper bot, its own trade log | 200 | -0.068 | -13.7 R |
| Backtest, next-bar fill, 0.10 % round-trip cost | 252 | -0.237 | -59.6 R |

The longer write-up, including the wrong turns, is in [docs/forward-vs-backtest.md](docs/forward-vs-backtest.md).

## How it fits together

```mermaid
flowchart LR
    A[1-minute OHLCV CSV] --> B[Resample to 3 min]
    B --> C["indicator.generate_signals()<br/>QQE + Hull + volume"]
    C --> D["Fill contract<br/>signal at close t → fill at open t+1"]
    D --> E[Stops from ATR known at t]
    E --> F["processTrades()<br/>3 take-profit legs, trailing stop"]
    F --> G["runSweep()<br/>216 exit configurations"]
    G --> H[Net of costs<br/>vs buy-and-hold]
    C -.same indicator file.-> I[bot/ paper or live bot]
    I -.its trade log.-> J[Parity test]
    F -.same candles.-> J
```

The bot and the backtester load the same `indicator.py`, and the parity test runs the backtester on the candles the bot recorded and compares the result with the bot's log.

## What's in the repo

| Path | What it is |
|---|---|
| `backtest/app.py` | Flask app: upload candles and an indicator, run the sweep, export and chart trades |
| `backtest/tests/` | 15 tests: fill contract, costs, trade-ID isolation, parity with the paper bot |
| `backtest/tests/fixtures/paper_run_2026-01/` | The paper bot's recorded candles, its indicator and its trade log |
| `bot/` | The paper/live bot for MEXC (LINK/USDT, 3 take-profit legs, trailing stop) |
| `ports/` | The same indicator as a PyneCore port of the TradingView script and as a MetaTrader 5 script |
| `docs/` | The write-up and the [audit notes](docs/audit-notes.md): what was fixed, what is still open |
| `docs/data/run165_trades.csv` | Every trade behind the chart |

## The rules the engine now follows

- **Fills:** a signal from the close of bar *t* is filled at the open of bar *t+1*. The stop distance uses ATR as known at bar *t*. `BT_FILL_MODE=same_bar` reproduces the old behaviour, only for comparison.
- **Costs:** `BT_COST_ROUND_TRIP_PCT` (default `0.10`, a placeholder: set it to your venue's fees and spread) is charged once per trade. All sweep statistics are net of it; `ExpGross` is before costs.
- **Benchmark:** `BuyHold%` (first open to last close) sits next to `Return%`, which compounds the net R results at `BT_RISK_PER_TRADE_PCT` per trade.
- **Trade isolation:** a target hit on trade 1 can no longer move the stop of trade 10 (an earlier prefix-match bug).

## Run it

Requires Python 3.10+ and **pandas 2.x**. pandas 3 changes string and boolean handling, which alters the indicator's signals.

```bash
cd backtest
pip install -r requirements.txt
python -m unittest discover -s tests -t . -v     # 15 tests, under a minute
FLASK_SECRET_KEY=change-me python app.py         # http://localhost:5000
```

The tests run without Flask or `ta` installed; small stand-ins are used when those packages are missing.

## What I learned

- A backtest that beats a forward test by this much is a bug until proven otherwise. The fastest way to find it was to make the two engines run on identical candles and compare trade by trade.
- Several plausible explanations were wrong first (parameter mismatch, R measured in dollars, different market regimes). Each was ruled out with a number before moving on.
- Costs matter more than they look: with a stop about 0.5 % from entry, every 0.10 % of fees and spread costs about 0.2 R per trade.

## Status

Research code. The strategy has no demonstrated edge, and nothing here is financial advice. The bot defaults to paper trading; `--live` places real orders and needs API keys in a local `.env` that must never be committed.

## License

All rights reserved. You're welcome to read the code and run it to evaluate my work. Anything else needs my permission, see [LICENSE](LICENSE). The indicator files build on public TradingView scripts by Mihkel00 and InSilico and are excluded from this.
