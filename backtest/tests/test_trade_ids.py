"""Trade 1 reaching its first target must not move the stop of trade 10 (notes: ISS-001)."""
import unittest

import numpy as np

from tests._support import frame, load_engine, params

eng = load_engine()


class TradeIds(unittest.TestCase):
    def test_trailing_stop_only_touches_its_own_trade(self):
        flat = (100, 100.2, 99.9, 100)
        rows = [flat, flat] + [flat] * 8 + [(104, 104.5, 103.5, 104.2), (104.5, 105.5, 104.2, 105.0), (105, 105.4, 104.8, 105.2)]
        df = frame(rows)
        df["StopPx_ATR2"] = np.nan
        df.loc[1, ["Side", "StopPx_ATR2"]] = [1, 95.0]        # trade 1: risk 5, targets 105 / 110
        for i in range(2, 10):                                  # trades 2..9 stop out on their entry bar
            df.loc[i, ["Side", "StopPx_ATR2"]] = [1, 99.95]
        df.loc[10, ["Side", "StopPx_ATR2"]] = [1, 94.0]        # trade 10: risk 10, targets 114 / 124
        df["Side"] = df["Side"].astype(int)
        p = params(tp1_r=1.0, tp1_pct=0.5, tp2_r=2.0, tp2_pct=0.5, stop_option="trail-0.5r")
        out, trades = eng.processTrades(df, p, "StopPx_ATR2")
        self.assertEqual(len(trades), 10)
        # Bar 11: trade 1 hits 105 -> half closed at +1R -> 0.5R booked, its runner trails to 102.5.
        self.assertAlmostEqual(float(out.at[1, "R_Result"]), 0.5, places=9)
        # Trade 10 never reached 114 and never fell to 94: nothing may be booked for it.
        self.assertEqual(out.at[10, "R_Result"], "", "trade 10 was altered by trade 1's trailing stop")


if __name__ == "__main__":
    unittest.main()
