"""The yardstick: the money a score makes, per unit of tilt, in bp of return.

OAS series are in percent on the trading calendar. A position decided on a decision date takes effect `delay` trading
days later, at the close, and earns from the next trading day on.
"""
from collections.abc import Callable

import numpy as np
import pandas as pd

from ig_oas.models.score import phase_dates

CALL_COLUMNS = ["start", "end", "score", "months", "money", "oas_change_bp", "right"]


def unit_pnl(oas: pd.Series, sd: float) -> pd.Series:
    """P&L of a +1 tilt over each trading day: carry for the calendar days since the previous trading day, less
    spread duration times the OAS change. Zero on the first date and where the OAS is missing."""
    bp = oas * 100.0
    days = oas.index.to_series().diff().dt.days.to_numpy()
    return (bp.shift(1) * days / 365.0 - sd * bp.diff()).fillna(0.0)


def held(score: pd.Series, index: pd.DatetimeIndex, delay: int) -> pd.Series:
    """Position in force at the close of each date: the latest score whose decision row plus delay has been reached."""
    rows = index.get_indexer(score.index)
    if (rows < 0).any():
        raise ValueError("a decision date is not on the calendar")
    latest = np.searchsorted(rows + delay, np.arange(len(index)), side="right") - 1   # last decision in effect at each row
    values = score.to_numpy(dtype=float)
    return pd.Series(np.where(latest >= 0, values[np.clip(latest, 0, None)], 0.0) if len(values) else np.zeros(len(index)), index=index)


def _pnl(score: pd.Series, unit: pd.Series, delay: int) -> pd.Series:
    return held(score, unit.index, delay).shift(1).fillna(0.0) * unit


def pnl(score: pd.Series, oas: pd.Series, sd: float, delay: int) -> pd.Series:
    """Daily P&L of the score: the position at the previous close times the day's unit P&L."""
    return _pnl(score, unit_pnl(oas, sd), delay)


def summary(daily: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    """Money a year, return to risk on calendar-month P&L, and the maximum drawdown of cumulative P&L."""
    d = daily.loc[start:end]
    cum = d.cumsum().to_numpy()
    peak = np.maximum.accumulate(np.r_[0.0, cum])[1:]            # a loss from the first day counts
    monthly = d.groupby(d.index.to_period("M")).sum()
    sd_m = monthly.std()
    return {"money_py": float(d.sum() / ((end - start).days / 365.25)),
            "ratio": float(monthly.mean() / sd_m * np.sqrt(12)) if sd_m > 0 else np.nan,
            "max_dd": float((cum - peak).min()) if len(cum) else 0.0}


def calls(score: pd.Series, oas: pd.Series, sd: float, delay: int, start: pd.Timestamp | None = None,
          end: pd.Timestamp | None = None) -> pd.DataFrame:
    """One row per run of the same non-zero score. Money is counted inside [start, end]; the OAS change and `right`
    describe the whole call. A call that ended at or before `start` is left out."""
    index, last = oas.index, len(oas) - 1
    daily = pnl(score, oas, sd, delay)
    v, d = score.to_numpy(), score.index
    rows, i = [], 0
    while i < len(v):
        j = i
        while j < len(v) and v[j] == v[i]:
            j += 1
        open_call = j == len(v)
        if v[i] != 0 and (start is None or open_call or d[j] > start):
            a = min(index.get_loc(d[i]) + delay, last)
            e = last if open_call else min(index.get_loc(d[j]) + delay, last)
            change = (oas.iloc[e] - oas.iloc[a]) * 100.0
            rows.append({"start": d[i], "end": pd.NaT if open_call else d[j], "score": int(v[i]), "months": (e - a) / 21.0,
                         "money": float(daily.iloc[a + 1:e + 1].loc[start:end].sum()), "oas_change_bp": float(change),
                         "right": bool(change > 0) if v[i] < 0 else bool(change < 0)})
        i = j
    return pd.DataFrame(rows, columns=CALL_COLUMNS)


def displaced(score: pd.Series, oas: pd.Series, sd: float, delay: int, start: pd.Timestamp, end: pd.Timestamp,
              min_shift: int = 12) -> dict:
    """No-skill reference: the score values shifted circularly by k decision dates, for every k from min_shift to
    n - min_shift. Position P&L has no exit bias, so this distribution is centred where a signal with no timing sits."""
    unit, years, v = unit_pnl(oas, sd), (end - start).days / 365.25, score.to_numpy()
    actual = _pnl(score, unit, delay).loc[start:end].sum() / years
    shifted = np.array([_pnl(pd.Series(np.roll(v, k), index=score.index), unit, delay).loc[start:end].sum() / years
                        for k in range(min_shift, len(v) - min_shift + 1)])
    return {"n": len(shifted), "mean_py": float(shifted.mean()), "sd_py": float(shifted.std()),
            "share_at_or_above": float((shifted >= actual).mean())}


def changes_per_year(score: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> float:
    changed = score[score.ne(score.shift()) & score.shift().notna()]
    return len(changed.loc[start:end]) / ((end - start).days / 365.25)


def across_phases(score_fn: Callable[[pd.DatetimeIndex], pd.Series], index: pd.DatetimeIndex, first: pd.Timestamp, step: int,
                  oas: pd.Series, sd: float, delay: int, start: pd.Timestamp, end: pd.Timestamp) -> pd.DataFrame:
    """The same rule decided every `step` trading days, started at each of the `step` possible offsets."""
    unit, rows = unit_pnl(oas, sd), []
    for offset in range(step):
        sc = score_fn(phase_dates(index, first, step, offset))
        c = calls(sc, oas, sd, delay, start, end)
        rows.append({"offset": offset, **summary(_pnl(sc, unit, delay), start, end), "changes_py": changes_per_year(sc, start, end),
                     "n_calls": len(c), "calls_made_money": float((c["money"] > 0).mean()) if len(c) else np.nan,
                     "worst_call": float(c["money"].min()) if len(c) else np.nan})
    return pd.DataFrame(rows)
