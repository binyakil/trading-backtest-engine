# Why the paper bot lost while the backtest won

## The question

The TripleTP strategy (Run 165: LINK/USDT, ATR(14)x2 stop, take profits at
1R/2R/3R split 40/30/30, 0.5R trailing stop) looked profitable in the sweep
backtester. The same strategy, run as a paper bot (dry run, no real orders) on
MEXC from 20 Jan to 20 Feb 2026, lost money: **-0.068 R per trade over 200
trades**. Market change, or a backtest measuring something no bot can do?

## Wrong turns

Several explanations were tried before the real one:

1. **Different time periods.** The first comparison put the bot's Jan-Feb 2026
   log next to a backtest on Jul-Sep 2025 data. That is not a comparison of
   engines at all, so the backtest was re-run on the candles the bot itself
   recorded.
2. **Parameter mismatch.** The backtest used RSI(6, 5) while the bot ran
   RSI(14, 10). This was a real mismatch, but not the cause of the gap.
3. **R units.** One trade export reported P&L in USDT and labelled it "R".
   Normalising by the risk at entry (|entry - stop| x size) fixed the numbers,
   but again not the gap.

Lesson: compare on identical data before blaming "market regime".

## The actual cause: same-bar fills (look-ahead)

The backtester computed the signal from a bar's close and volume, then entered
at that **same bar's open** and checked stops and targets against the same
bar's high and low. In other words it traded on information that only exists
after the bar has closed. The live bot cannot do that: it sees the closed bar
and fills on the next one.

Run 165 re-run on the bot's own candles (20 Jan - 20 Feb 2026):

| Fill model | Result |
|---|---|
| Same-bar fill (old engine) | +0.334 R per trade |
| Next-bar fill (what a live bot can do) | -0.015 R per trade |
| Paper bot, actual | -0.068 R per trade (200 trades) |

With next-bar fills the backtest lands close to the paper bot; the remaining
difference is within the parity tolerance (see below). Re-running the full sweep with next-bar
fills, **0 of 216 configurations were positive**. The edge was an artefact of
the simulator, not a property of the strategy.

## The fix

- The engine now follows an explicit fill contract: decisions use completed
  bars only and fill at the next bar's open; exits are checked from that bar on.
- Trailing-stop updates match trades by exact trade id (trade 1 no longer moves
  trade 10's stop).
- Trading costs can be charged per trade and are expressed in R.
- `backtest/tests/test_paper_parity.py` replays the paper bot's recorded candles
  (`tests/fixtures/paper_run_2026-01`) and checks that the engine's expectancy
  and win rate stay within fixed tolerances of the bot's own result (0.10 R per
  trade, 6 percentage points). Further tests cover the fill contract, costs and
  trade ids.

The status of every issue from the audit is in [audit-notes.md](audit-notes.md).
