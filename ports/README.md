# Ports

The strategy's indicator (QQE MOD + Hull Suite + volume oscillator) on two other platforms. They are reference material, not maintained.

| File | What it is |
|---|---|
| `pynecore_tsa_qqe_mod_hull_volosc.py` | The TradingView Pine script, compiled to Python with PyneComp for the open-source PyneCore runtime |
| `strategy_tsa_qqe_wrapper.py` | A wrapper that turns that indicator's output into the `Side` column the backtester expects |
| `mt5_strategy.py` | A MetaTrader 5 version of the strategy |

The Pine script combines publicly shared TradingView indicators (QQE MOD, Hull Suite, a volume oscillator). Credit for those belongs to their original authors; check the licence on each original script before reusing this code.
