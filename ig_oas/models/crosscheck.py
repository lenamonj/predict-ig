"""Comparator rules for the evidence tables and the index-only cross-check shown beside each score. None has a vote.

VAL is the trailing 10-year z of a log spread level (positive = wide against its own history). MOM is the log change of
the target over the trend window (positive = widening).
"""
import numpy as np
import pandas as pd

from ig_oas.features.zscore import trailing_z
from ig_oas.models.score import hold_path

WINDOW, MIN_PERIODS, CLIP = 2520, 1260, 3.0


def val_z(level: pd.Series) -> pd.Series:
    return trailing_z(np.log(level), WINDOW, MIN_PERIODS, CLIP)


def trend(target: pd.Series, n: int) -> pd.Series:
    return np.log(target) - np.log(target.shift(n))


def raw_valuation(val: np.ndarray) -> np.ndarray:
    return np.where(val > 0, 1, -1)


def raw_trend(mom: np.ndarray) -> np.ndarray:
    return np.where(mom > 0, -1, 1)


def raw_gate(val: np.ndarray, mom: np.ndarray) -> np.ndarray:
    """-1 when rich and widening, +1 when cheap and tightening, otherwise 0."""
    return np.where((val < 0) & (mom > 0), -1, np.where((val > 0) & (mom < 0), 1, 0))


def _features(val: pd.Series, mom: pd.Series, dates: pd.DatetimeIndex) -> pd.DataFrame:
    return pd.DataFrame({"val": val, "mom": mom}).reindex(dates).dropna()


def comparators(baa_lt: pd.Series, target: pd.Series, dates: pd.DatetimeIndex, hold: int, trend_window: int) -> dict[str, pd.Series]:
    """Always +1, valuation alone, trend alone and the gate, on the dates where VAL (from baa_lt) and MOM both exist."""
    t = target.dropna()
    f = _features(val_z(baa_lt.dropna()).reindex(t.index, method="ffill"), trend(t, trend_window), dates)
    val, mom = f["val"].to_numpy(), f["mom"].to_numpy()
    held = {name: pd.Series(hold_path(raw, hold), index=f.index, dtype=int)
            for name, raw in (("valuation", raw_valuation(val)), ("trend", raw_trend(mom)), ("gate", raw_gate(val, mom)))}
    return {"always +1": pd.Series(1, index=f.index, dtype=int), **held}


def live_gate(target: pd.Series, dates: pd.DatetimeIndex, hold: int, trend_window: int) -> pd.Series:
    """The gate from the target series alone: VAL is taken from the target's own level."""
    t = target.dropna()
    f = _features(val_z(t), trend(t, trend_window), dates)
    return pd.Series(hold_path(raw_gate(f["val"].to_numpy(), f["mom"].to_numpy()), hold), index=f.index, dtype=int)
