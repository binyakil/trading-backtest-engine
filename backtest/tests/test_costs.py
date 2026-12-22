"""Costs are charged once per trade, in R, and the sweep table is net of them."""
import unittest

import numpy as np

from tests._support import frame, load_engine, params

eng = load_engine()


def one_long():
    # Bar 1: long at 100, stop 99 (risk 1). Bar 2 trades up to 102.
    df = frame([(100, 100.2, 99.9, 100), (100, 100.3, 99.8, 100.2), (100.2, 102.0, 100.1, 101.9), (101.9, 102, 101.8, 101.9)])
    df.loc[1, "Side"] = 1
    df["StopPx_ATR2"] = np.nan
    df.loc[1, "StopPx_ATR2"] = 99.0
    return df


class Costs(unittest.TestCase):
    def test_cost_in_r_by_hand(self):
        # 0.10% of 100 = 0.10 price units; stop distance 1.0 -> 0.10 R
        self.assertAlmostEqual(float(eng.trade_cost_in_r([100.0], [1.0], 0.10).iloc[0]), 0.10, places=12)
        # same cost, tighter stop of 0.5 -> 0.20 R
        self.assertAlmostEqual(float(eng.trade_cost_in_r([100.0], [0.5], 0.10).iloc[0]), 0.20, places=12)
        self.assertEqual(float(eng.trade_cost_in_r([100.0], [0.0], 0.10).iloc[0]), 0.0)

    def test_net_result_of_a_single_winner(self):
        out, _ = eng.processTrades(one_long(), params(tp1_r=1.0), "StopPx_ATR2")
        gross, cost, net = eng.net_r_results(out, 0.10)
        self.assertEqual(len(net), 1)
        self.assertAlmostEqual(float(gross.iloc[0]), 1.0, places=9)
        self.assertAlmostEqual(float(net.iloc[0]), 0.9, places=9)

    def test_sweep_table_is_net_and_reports_gross_cost_and_benchmark(self):
        table = eng.runSweep(one_long(), "ATR×2", cost_round_trip_pct=0.10, fill_mode="next_open")
        for col in ("ExpGross", "CostRT%", "NetR", "Return%", "BuyHold%", "FillMode"):
            self.assertIn(col, table.columns)
        row = table[table.RunID == 1].iloc[0]   # 1R and 1.5R targets, 50/50, static stop
        self.assertAlmostEqual(row["ExpGross"], 1.25, places=3)
        self.assertAlmostEqual(row["Expectancy"], 1.15, places=3)
        self.assertAlmostEqual(row["BuyHold%"], 1.9, places=1)   # 100 -> 101.9
        self.assertEqual(row["FillMode"], "next_open")

    def test_zero_cost_changes_nothing(self):
        table = eng.runSweep(one_long(), "ATR×2", cost_round_trip_pct=0.0)
        row = table[table.RunID == 1].iloc[0]
        self.assertAlmostEqual(row["Expectancy"], row["ExpGross"], places=9)


if __name__ == "__main__":
    unittest.main()
