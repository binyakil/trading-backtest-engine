"""
Wrapper that runs the PyneCore-converted TSA QQE indicator and exposes the
generate_signals(df) contract expected by app.py.
"""

from __future__ import annotations

from contextlib import contextmanager
import os
import sys
from datetime import datetime, timezone, time as time_cls
from pathlib import Path
from types import SimpleNamespace
from typing import Iterator, List

import pandas as pd

try:
    import pynecore.core.import_hook  # noqa: F401  # ensure AST transformer is active
    from pynecore import lib as pine_lib
    from pynecore.core import script_runner as _script_runner
    from pynecore.core.script_runner import ScriptRunner
    from pynecore.core.syminfo import SymInfo, SymInfoInterval, SymInfoSession
    from pynecore.types.ohlcv import OHLCV
    from pynecore.lib import ta as pine_ta
except ImportError as exc:  # pragma: no cover - surfaces immediately if PyneCore is missing
    raise ImportError(
        "PyneCore is required for this strategy. Install it from https://github.com/pynesys/pynecore "
        "before running this wrapper."
    ) from exc

os.environ.setdefault("PYNE_SAVE_SCRIPT_TOML", "0")

PYNECORE_SCRIPT_NAME = "v6_TSA_QQE_MOD__Hull__Vol-Osc.py"
LONG_KEY = "plotshape::LONG"
SHORT_KEY = "plotshape::SHORT"


def _ensure_request_module():
    if hasattr(pine_lib, "request"):
        return

    def _security(_symbol, _timeframe, expression, *_, **__):
        return expression

    pine_lib.request = SimpleNamespace(security=_security)  # type: ignore[attr-defined]
    import sys
    sys.modules["pynecore.lib.request"] = pine_lib.request  # type: ignore[attr-defined]


_ensure_request_module()


def _patch_set_lib_properties():
    original = _script_runner._set_lib_properties

    def wrapper(ohlcv, bar_index, tz, lib):
        original(ohlcv, bar_index, tz, lib)
        pine_ta.open = lib.open  # type: ignore[attr-defined]
        pine_ta.high = lib.high  # type: ignore[attr-defined]
        pine_ta.low = lib.low  # type: ignore[attr-defined]
        pine_ta.close = lib.close  # type: ignore[attr-defined]
        pine_ta.volume = lib.volume  # type: ignore[attr-defined]

    _script_runner._set_lib_properties = wrapper


_patch_set_lib_properties()


def generate_signals(df: pd.DataFrame) -> pd.DataFrame:
    """
    Execute the PyneCore indicator bar-by-bar and return df with Side/signal columns.
    """
    working = _prepare_frame(df)
    ohlcv = tuple(_df_to_ohlcv(working))
    if not ohlcv:
        raise ValueError("Need at least one candle to evaluate the strategy.")

    script_path = _resolve_script_path()
    syminfo = _build_syminfo(_infer_timeframe_seconds(working))

    with _plotshape_capture():
        runner = ScriptRunner(script_path, ohlcv, syminfo)
        plot_rows = _collect_plot_data(runner)

    if len(plot_rows) != len(working):
        raise RuntimeError(
            f"PyneCore returned {len(plot_rows)} rows for {len(working)} candles. "
            "Verify the OHLCV input integrity."
        )

    signals = _extract_sides(plot_rows)

    out = working.copy()
    out["Side"] = signals
    out["signal"] = out["Side"]
    return out


def _prepare_frame(df: pd.DataFrame) -> pd.DataFrame:
    required = ["Open", "High", "Low", "Close", "Volume"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required OHLCV columns: {', '.join(missing)}")

    working = df.copy()
    if "Epoch" in working.columns:
        working = working.sort_values("Epoch")
    elif isinstance(working.index, pd.DatetimeIndex):
        working = working.sort_index()
    else:
        raise ValueError("DataFrame must contain an 'Epoch' column or a DatetimeIndex.")
    return working


def _resolve_script_path() -> Path:
    root = _locate_project_root()
    script_path = root / "strategies" / "pynecore_scripts" / PYNECORE_SCRIPT_NAME
    if not script_path.exists():
        raise FileNotFoundError(f"PyneCore script not found at {script_path}")
    return script_path


def _locate_project_root() -> Path:
    current = Path(__file__).resolve()
    for parent in current.parents:
        if (parent / "strategies").is_dir():
            return parent
    raise RuntimeError("Unable to locate project root that contains the 'strategies' directory.")


def _df_to_ohlcv(df: pd.DataFrame) -> Iterator[OHLCV]:
    has_epoch = "Epoch" in df.columns
    for idx, row in df.iterrows():
        timestamp = _row_timestamp(row, idx if not has_epoch else None, has_epoch)
        yield OHLCV(
            timestamp=timestamp,
            open=float(row["Open"]),
            high=float(row["High"]),
            low=float(row["Low"]),
            close=float(row["Close"]),
            volume=float(row["Volume"]) if pd.notna(row["Volume"]) else 0.0,
        )


def _row_timestamp(row: pd.Series, index_value, has_epoch: bool) -> int:
    if has_epoch:
        return int(float(row["Epoch"]))
    if isinstance(index_value, pd.Timestamp):
        ts = index_value
        if ts.tzinfo is None:
            ts = ts.tz_localize("UTC")
        else:
            ts = ts.tz_convert("UTC")
        return int(ts.timestamp())
    if isinstance(index_value, datetime):
        ts = index_value
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        return int(ts.timestamp())
    raise ValueError("DatetimeIndex required when 'Epoch' is absent.")


def _infer_timeframe_seconds(df: pd.DataFrame) -> int:
    if "Epoch" in df.columns:
        base = pd.Series(df["Epoch"]).astype(float)
    else:
        base_index = pd.to_datetime(df.index, utc=True)
        base = pd.Series(base_index.astype("int64") / 10**9)
    diffs = base.diff().dropna()
    if diffs.empty:
        return 60
    modes = diffs.mode()
    if not modes.empty:
        step = int(abs(modes.iloc[0]))
    else:
        step = int(abs(diffs.median()))
    return max(step, 1)


def _build_syminfo(timeframe_seconds: int) -> SymInfo:
    opening_hours, starts, ends = _full_time_sessions()
    return SymInfo(
        prefix="PYNE",
        description="PyneCore synthetic symbol",
        ticker="LOCAL",
        currency="USD",
        basecurrency="USD",
        period=str(timeframe_seconds),
        type="crypto",
        mintick=0.0001,
        pricescale=10000,
        minmove=1,
        pointvalue=1.0,
        timezone="UTC",
        opening_hours=opening_hours,
        session_starts=starts,
        session_ends=ends,
        volumetype="base"
    )


def _full_time_sessions() -> tuple[List[SymInfoInterval], List[SymInfoSession], List[SymInfoSession]]:
    opening_hours: List[SymInfoInterval] = []
    starts: List[SymInfoSession] = []
    ends: List[SymInfoSession] = []
    for day in range(7):
        opening_hours.append(SymInfoInterval(day=day, start=time_cls(0, 0), end=time_cls(23, 59, 59)))
        starts.append(SymInfoSession(day=day, time=time_cls(0, 0)))
        ends.append(SymInfoSession(day=day, time=time_cls(23, 59, 59)))
    return opening_hours, starts, ends


def _collect_plot_data(runner: ScriptRunner) -> List[dict]:
    rows: List[dict] = []
    for payload in runner.run_iter():
        if len(payload) == 2:
            _, plot_dict = payload
        else:
            _, plot_dict, _ = payload
        rows.append(dict(plot_dict))
    return rows


def _extract_sides(plot_rows: List[dict]) -> List[int]:
    sides: List[int] = []
    for payload in plot_rows:
        long_hit = bool(payload.get(LONG_KEY, False))
        short_hit = bool(payload.get(SHORT_KEY, False))
        side = 1 if long_hit and not short_hit else -1 if short_hit and not long_hit else 0
        sides.append(side)
    return sides


@contextmanager
def _plotshape_capture():
    original = pine_lib.plotshape

    def recorder(condition, title=None, *_, **__):
        label = title or "plotshape"
        pine_lib._plot_data[f"plotshape::{label}"] = bool(condition)

    pine_lib.plotshape = recorder
    try:
        yield
    finally:
        pine_lib.plotshape = original
