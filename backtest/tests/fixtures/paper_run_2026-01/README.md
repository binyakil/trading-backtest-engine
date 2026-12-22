# Paper-bot parity fixture

- `input_ohlcv.csv`: candles the paper bot recorded on the VPS, 20 Jan to 20 Feb 2026 (MEXC, LINK/USDT).
- `indicator.py`: the indicator the bot ran (RSI 14/10), as saved with sweep run `run_2026-02-25_19-52-28`.
- `paper_trades.csv`: the bot's own trade log for the same period (dry run, no real orders).

Used by `tests/test_paper_parity.py`. Do not edit these files; the test compares against them.

The only change to `indicator.py` is `DEBUG_SIGNAL_LOGGING = False`, which turns off per-bar log lines; it does not affect the signals.
