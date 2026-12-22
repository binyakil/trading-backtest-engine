# Audit notes

An audit of the backtester in October 2026 listed the issues below. This page records what each one is and where it stands now.

| # | Issue | Status |
|---|---|---|
| 1 | Look-ahead in fills | Fixed |
| 2 | Trailing stop of one trade moved by another | Fixed |
| 3 | Partial closes counted before a trade is finished | Open |
| 4 | Backtest vs live equivalence | Partly covered |
| 5 | Simulation assumptions | Partly addressed, rest documented |

## 1. Look-ahead in fills: fixed

**Problem.** The strategy computes its signal from a bar's close and volume. The engine then entered at the open of that same bar and checked stops and targets against that bar's high and low, so every entry used information that did not exist yet.

**Fix.** Signals from the close of bar *t* are filled at the open of bar *t+1*, and the stop distance uses ATR as known at bar *t*. `BT_FILL_MODE=same_bar` keeps the old behaviour for comparison only.

**Tests.** `backtest/tests/test_fill_contract.py` checks that the fill and stop of a trade don't change when everything after the fill bar's open changes, and that the old mode does leak.

## 2. Trailing stop of one trade moved by another: fixed

**Problem.** After the first take-profit, the remaining legs of a trade move their stop. The engine found those legs with a prefix match on the trade id, so trade 1 also matched trades 10 to 19.

**Fix.** Exact match on the base trade id.

**Tests.** `backtest/tests/test_trade_ids.py` runs trade 1 and trade 10 side by side; it fails with the old prefix match.

## 3. Partial closes counted before a trade is finished: open

The R result of a trade is updated after every closed leg, and the sweep statistics include every row that has a result. A trade whose first leg hit its target but whose other legs were still open at the end of the data therefore counts with a partial result, while the trade export only lists fully closed trades. There is no liquidation at the end of the data.

Proposed: report completed trades, realised legs and open exposure separately, and close or exclude open positions at the end of the data.

## 4. Backtest vs live equivalence: partly covered

`backtest/tests/test_paper_parity.py` runs the engine on the candles the paper bot recorded (20 Jan to 20 Feb 2026) and requires expectancy within 0.10 R and win rate within 6 percentage points of the bot's own log. It compares totals, not individual trades.

The trade counts differ (252 in the backtest, 200 in the paper log). The bot builds its own 3-minute bars from 1-minute candles and waits 180 seconds between entries; the backtester models neither. Matching trade by trade would need both.

## 5. Simulation assumptions: partly addressed

- **Costs:** a flat round-trip cost in percent of the entry price (`BT_COST_ROUND_TRIP_PCT`) is now charged per trade. Funding, variable slippage, position sizing limits and exchange minimums are not modelled.
- **Same-bar stop and target:** when one bar touches both, the stop is assumed to hit first. That is conservative, not a measurement of the real order of prices.
- **Units:** `MaxDD%` is the drawdown of cumulative R relative to its peak, and `MAR` divides expectancy by that. Neither is an account drawdown or an annualised return. `Return%` compounds the R results at a fixed risk per trade and is meant for comparison with `BuyHold%` only.
