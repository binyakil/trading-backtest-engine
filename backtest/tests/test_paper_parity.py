"""The backtest on the bot's recorded candles must look like the bot's own paper result.

Tolerances were fixed before the comparison was automated:
expectancy within 0.10 R per trade, win rate within 6 percentage points.
"""
import unittest

import pandas as pd

from tests._support import FIXTURES, load_engine

eng = load_engine()
RUN = FIXTURES / "paper_run_2026-01"
RUN_165 = dict(tp1_r=1.0, tp1_pct=0.4, tp2_r=2.0, tp2_pct=0.3, tp3_r=3.0, tp3_pct=0.3,
               stop_option="trail-0.5r", conflict_mode="hedged")   # what the bot was configured with


def paper_stats():
    t = pd.read_csv(RUN / "paper_trades.csv")
    r = t["pnl"] / (t["size"] * (t["entry_price"] - t["stop_price"]).abs())
    return float(r.mean()), float((t["pnl"] > 0).mean() * 100), len(t)


class PaperParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw = pd.read_csv(RUN / "input_ohlcv.csv", header=None, engine="python", on_bad_lines="skip")
        candles = eng.resample_ohlcv(eng.normalize_ohlcv_csv(raw), target_minutes=3)
        cls.signals = eng.safe_exec_indicator(candles, RUN)
        cls.results = {}
        for mode in ("same_bar", "next_open"):
            df = eng.add_stopppx_methods(eng.apply_fill_contract(cls.signals, mode), mode)
            out, _ = eng.processTrades(df, RUN_165, "StopPx_ATR2")
            gross, _, _ = eng.net_r_results(out, 0.0)
            cls.results[mode] = (float(gross.mean()), float((gross > 0).mean() * 100), len(gross))
        cls.paper = paper_stats()

    def test_paper_log_is_the_one_we_measured(self):
        exp, win, n = self.paper
        self.assertEqual(n, 200)
        self.assertAlmostEqual(exp, -0.068, places=3)
        self.assertAlmostEqual(win, 47.0, places=1)

    def test_old_fill_rule_reproduces_the_saved_sweep_number(self):
        exp, win, n = self.results["same_bar"]
        self.assertAlmostEqual(exp, 0.334, places=3)   # sweep_results.csv, Run 165

    def test_next_open_matches_the_paper_bot(self):
        exp, win, n = self.results["next_open"]
        p_exp, p_win, _ = self.paper
        self.assertLessEqual(abs(exp - p_exp), 0.10, f"backtest {exp:.3f} R vs paper {p_exp:.3f} R")
        self.assertLessEqual(abs(win - p_win), 6.0, f"backtest {win:.1f}% vs paper {p_win:.1f}%")

    def test_the_old_rule_overstated_the_result(self):
        self.assertGreater(self.results["same_bar"][0] - self.results["next_open"][0], 0.2)


if __name__ == "__main__":
    unittest.main()
