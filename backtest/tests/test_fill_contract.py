"""A signal from the close of bar t may only be filled at the open of bar t+1."""
import unittest

from tests._support import frame, load_engine, params

eng = load_engine()
T = 30  # bar whose close produces the signal


def bars(n=40):
    rows = []
    for i in range(n):
        o = 100.0 + 0.1 * i
        rows.append((o, o + 0.6, o - 0.4, o + 0.1))
    return frame(rows)


def run(df, mode):
    df = eng.apply_fill_contract(df, mode)
    df = eng.add_stopppx_methods(df, mode)
    out, _ = eng.processTrades(df, params(tp1_r=50.0), "StopPx_ATR2")  # target far away: only the entry matters
    return out


class FillContract(unittest.TestCase):
    def test_next_open_fills_one_bar_after_the_signal(self):
        df = bars()
        df.loc[T, "Side"] = 1
        atr = eng.AverageTrueRange(high=df["High"], low=df["Low"], close=df["Close"], window=14).average_true_range()
        out = run(df, "next_open")
        self.assertEqual(out.at[T, "EntryPx"], "", "no fill on the signal bar")
        self.assertEqual(out.at[T + 1, "EntryPx"], df.at[T + 1, "Open"])
        self.assertAlmostEqual(out.at[T + 1, "RiskPts"], 2 * atr[T], places=9)
        self.assertEqual(list(out["SignalSide"][[T, T + 1]]), [1, 0], "raw signal is kept")

    def test_same_bar_mode_reproduces_the_old_behaviour(self):
        df = bars()
        df.loc[T, "Side"] = 1
        out = run(df, "same_bar")
        self.assertEqual(out.at[T, "EntryPx"], df.at[T, "Open"])

    def test_fill_and_stop_do_not_depend_on_the_fill_bar_itself(self):
        base = bars()
        base.loc[T, "Side"] = 1
        changed = base.copy()
        # Everything after the open of the fill bar is different.
        changed.loc[T + 1, ["High", "Low", "Close"]] = [base.at[T + 1, "Open"] + 5, base.at[T + 1, "Open"] - 0.1, base.at[T + 1, "Open"] + 4]
        changed.loc[T + 2:, ["Open", "High", "Low", "Close"]] += 7.0
        a, b = run(base, "next_open"), run(changed, "next_open")
        self.assertEqual(a.at[T + 1, "EntryPx"], b.at[T + 1, "EntryPx"])
        self.assertAlmostEqual(a.at[T + 1, "RiskPts"], b.at[T + 1, "RiskPts"], places=12)

    def test_same_bar_mode_leaks_the_signal_bar_into_its_own_stop(self):
        base = bars()
        base.loc[T, "Side"] = 1
        changed = base.copy()
        changed.loc[T, ["High", "Low", "Close"]] = [base.at[T, "Open"] + 5, base.at[T, "Open"] - 0.1, base.at[T, "Open"] + 4]
        a, b = run(base, "same_bar"), run(changed, "same_bar")
        self.assertNotAlmostEqual(a.at[T, "RiskPts"], b.at[T, "RiskPts"], places=6)

    def test_no_trade_before_atr_exists(self):
        df = bars()
        df.loc[3, "Side"] = 1
        out = run(df, "next_open")
        self.assertTrue((out["EntryPx"] == "").all())

    def test_unknown_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            eng.apply_fill_contract(bars(), "whatever")


if __name__ == "__main__":
    unittest.main()
