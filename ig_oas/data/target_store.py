"""Append-only store for the target OAS series. One parquet per series: date, value, source, pulled_at.

Nothing overwrites a stored value. A source that restates a past value stops the run; a value for a day that was
blank is inserted. Prints on non-trading days are kept here; the trading calendar drops them when the series is used.
"""
from pathlib import Path

import numpy as np
import pandas as pd

COLUMNS = ["date", "value", "source", "pulled_at"]
TOLERANCE = 1e-9


class TargetStoreError(Exception):
    pass


def store_file(store_dir: Path, series_id: str) -> Path:
    return store_dir / f"{series_id}.parquet"


def append(store_dir: Path, series_id: str, obs: pd.DataFrame, source: str, pulled_at: pd.Timestamp) -> int:
    """Add observations (columns date, value) that are not stored yet. Returns the number of new rows."""
    new = obs[["date", "value"]].dropna(subset=["value"]).drop_duplicates("date", keep="last")
    new = new.assign(date=pd.to_datetime(new["date"]), source=source, pulled_at=pulled_at)
    f = store_file(store_dir, series_id)
    if not f.exists():
        added, out = new, new
    else:
        old = pd.read_parquet(f)
        both = new.merge(old[["date", "value"]], on="date", suffixes=("", "_stored"))
        changed = both[(both["value"] - both["value_stored"]).abs() > TOLERANCE]
        if not changed.empty:
            row = changed.iloc[0]
            raise TargetStoreError(f"{series_id}: the stored value for {row['date'].date()} is {row['value_stored']} and the "
                                   f"source now gives {row['value']}; nothing was written")
        added = new[~new["date"].isin(old["date"])]
        out = pd.concat([old, added[COLUMNS]], ignore_index=True)
    if added.empty:
        return 0
    store_dir.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")                                              # written whole, then swapped in: a crash cannot leave half a file
    out[COLUMNS].sort_values("date").reset_index(drop=True).to_parquet(tmp, index=False)
    tmp.replace(f)
    return len(added)


def read(store_dir: Path, series_id: str) -> pd.Series:
    f = store_file(store_dir, series_id)
    if not f.exists():
        raise TargetStoreError(f"no stored history for {series_id} at {f}")
    df = pd.read_parquet(f)
    return pd.Series(df["value"].to_numpy(dtype=float), index=pd.DatetimeIndex(df["date"], name="date"), name=series_id)


def gaps(s: pd.Series, max_days: int = 5) -> list[tuple[pd.Timestamp, pd.Timestamp, int]]:
    """Consecutive observations more than max_days calendar days apart: (before, after, days)."""
    days = s.index.to_series().diff().dt.days.to_numpy()
    return [(s.index[i - 1], s.index[i], int(days[i])) for i in np.flatnonzero(days > max_days)]
