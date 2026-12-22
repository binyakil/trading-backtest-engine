"""Load app.py for tests, with or without Flask and ta installed."""
import importlib.util
import os
import sys
import types
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ENGINE_DIR = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).resolve().parent / "fixtures"
_engine = None


def _stub_flask():
    flask = types.ModuleType("flask")

    class Flask:
        def __init__(self, *a, **k):
            self.config = {}
            self.secret_key = None

        def route(self, *a, **k):
            return lambda f: f

        def run(self, *a, **k):
            pass

    flask.Flask = Flask
    for name in ("render_template", "request", "redirect", "url_for", "flash"):
        setattr(flask, name, lambda *a, **k: None)
    sys.modules["flask"] = flask


def _stub_ta():
    """Same Wilder ATR as ta.volatility.AverageTrueRange (zeros until the window fills)."""
    ta = types.ModuleType("ta")
    vol = types.ModuleType("ta.volatility")
    trend = types.ModuleType("ta.trend")

    class AverageTrueRange:
        def __init__(self, high, low, close, window=14):
            self.h, self.l, self.c, self.w = high, low, close, window

        def average_true_range(self):
            prev = self.c.shift(1)
            tr = pd.concat([self.h - self.l, (self.h - prev).abs(), (self.l - prev).abs()], axis=1).max(axis=1)
            atr = np.zeros(len(self.c))
            if len(atr) >= self.w:
                atr[self.w - 1] = tr.iloc[: self.w].mean()
                values = tr.values
                for i in range(self.w, len(atr)):
                    atr[i] = (atr[i - 1] * (self.w - 1) + values[i]) / self.w
            return pd.Series(atr, index=self.c.index)

    class PSARIndicator:
        def __init__(self, high, low, close):
            self.c = close

        def psar(self):
            return pd.Series(np.nan, index=self.c.index)

    vol.AverageTrueRange = AverageTrueRange
    trend.PSARIndicator = PSARIndicator
    sys.modules.update({"ta": ta, "ta.volatility": vol, "ta.trend": trend})


def load_engine():
    global _engine
    if _engine is not None:
        return _engine
    warnings.filterwarnings("ignore")
    try:
        import flask  # noqa: F401
    except ImportError:
        _stub_flask()
    try:
        import ta.volatility  # noqa: F401
        import ta.trend  # noqa: F401
    except ImportError:
        _stub_ta()
    os.chdir(ENGINE_DIR)  # app.py creates outputs/ relative to the working directory
    spec = importlib.util.spec_from_file_location("bt_engine_app", ENGINE_DIR / "app.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    _engine = module
    return module


def frame(rows):
    """rows: list of (Open, High, Low, Close) -> OHLCV frame with Epoch and Side=0."""
    df = pd.DataFrame(rows, columns=["Open", "High", "Low", "Close"]).astype(float)
    df.insert(0, "Epoch", [1_700_000_000 + 180 * i for i in range(len(df))])
    df["Volume"] = 1.0
    df["Side"] = 0
    return df


def params(tp1_r=1.0, tp1_pct=1.0, tp2_r=0, tp2_pct=0, tp3_r=0, tp3_pct=0,
           stop_option="static", conflict_mode="hedged"):
    return dict(tp1_r=tp1_r, tp1_pct=tp1_pct, tp2_r=tp2_r, tp2_pct=tp2_pct, tp3_r=tp3_r,
                tp3_pct=tp3_pct, stop_option=stop_option, conflict_mode=conflict_mode)
