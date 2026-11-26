import numpy as np
import pandas as pd
import pandas_market_calendars as mcal


def trading_calendar(start: str, end: pd.Timestamp) -> pd.DatetimeIndex:
    sched = mcal.get_calendar("NYSE").schedule(start_date=start, end_date=end.strftime("%Y-%m-%d"))
    return pd.DatetimeIndex(sched.index.tz_localize(None).normalize(), name="date")


def on_calendar(released: pd.Series, cal: pd.DatetimeIndex, ffill_limit_days: int | None = None) -> pd.Series:
    """Value known at each trading date: last release on or before that date, forward-filled.

    With ffill_limit_days, a value older than that many calendar days is not carried, so a series that stops
    being quoted (DGS30 in 2002-2006) shows a gap instead of a stale level.
    """
    s = released[~released.index.duplicated(keep="last")].sort_index()
    pos = s.index.searchsorted(cal, side="right") - 1
    clipped = np.clip(pos, 0, None)
    vals = np.where(pos >= 0, s.to_numpy()[clipped], np.nan)
    if ffill_limit_days is not None:
        age = (cal - s.index[clipped]).days
        vals = np.where(age > ffill_limit_days, np.nan, vals)
    return pd.Series(vals, index=cal)


def realized_vol_bp(yield_pct: pd.Series, window: int) -> pd.Series:
    """Annualized realized vol of daily yield changes, in bp (same scale as MOVE)."""
    return (yield_pct.diff() * 100).rolling(window).std() * np.sqrt(252)


def add_derived(panel: pd.DataFrame, derived: dict) -> pd.DataFrame:
    for name, spec in derived.items():
        a, b = spec["inputs"]
        if spec["op"] == "coalesce":
            panel[name] = panel[a].combine_first(panel[b])
        elif spec["op"] == "spread":
            panel[name] = panel[a] - panel[b]
        elif spec["op"] == "coalesce_realized_vol":
            # Before the first observation of `a`, use realized vol of `b`; never fill gaps after it starts
            fallback = realized_vol_bp(panel[b], spec["window"])
            first_a = panel[a].first_valid_index()
            panel[name] = panel[a].where(panel.index >= first_a, fallback) if first_a is not None else fallback
        else:
            raise ValueError(f"unknown derived op {spec['op']} for {name}")
    return panel


def ffill_limits(series_map: dict) -> dict[str, int]:
    """Per-series forward-fill limits (calendar days) declared in series_map.yaml as ffill_limit_days."""
    return {sid: spec["ffill_limit_days"] for sid, spec in series_map.items() if "ffill_limit_days" in spec}


def build_panel(released: dict[str, pd.Series], cal: pd.DatetimeIndex, derived: dict,
                ffill_limits: dict[str, int] | None = None) -> pd.DataFrame:
    limits = ffill_limits or {}
    panel = pd.DataFrame({sid: on_calendar(s, cal, limits.get(sid)) for sid, s in released.items()}, index=cal)
    return add_derived(panel, derived)
