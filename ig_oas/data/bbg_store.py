"""Bloomberg pulls on disk: the budget, the request plan and the series files. No Bloomberg import here.

Every returned value is counted as one pull, the strictest reading of the terminal's daily limit, and no request may
return more rows than the terminal's row limit. The log is the only memory of what was spent, so it is never edited.
"""
from pathlib import Path

import pandas as pd

LOG_COLUMNS = ["when", "mode", "series", "ticker", "field", "start", "end", "planned", "rows"]
SERIES_COLUMNS = ["date", "value", "pulled_at"]
TOLERANCE = 1e-9


class BudgetError(Exception):
    pass


def windows(start: pd.Timestamp, end: pd.Timestamp, max_rows: int) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """[start, end] cut into consecutive date ranges that each hold at most max_rows weekdays."""
    days = pd.bdate_range(start, end)
    if days.empty:
        return []
    cuts = list(range(0, len(days), max_rows))
    return [(start if i == 0 else days[i], end if i + max_rows >= len(days) else days[i + max_rows - 1]) for i in cuts]


def planned_rows(start: pd.Timestamp, end: pd.Timestamp) -> int:
    """The most rows a daily request over [start, end] can return: one per weekday."""
    return len(pd.bdate_range(start, end))


def read_log(log_file: Path) -> pd.DataFrame:
    if not log_file.exists():
        return pd.DataFrame(columns=LOG_COLUMNS)
    return pd.read_csv(log_file, parse_dates=["when"])


def spent(log: pd.DataFrame, now: pd.Timestamp, window_hours: int) -> dict:
    """Points and requests charged in the trailing window. A request is charged what it could have returned."""
    recent = log[log["when"] > now - pd.Timedelta(hours=window_hours)]
    return {"points": int(recent[["planned", "rows"]].max(axis=1).sum()), "requests": len(recent)}


def check(log: pd.DataFrame, now: pd.Timestamp, planned: int, budget: dict) -> None:
    """Raise before a request that would break the budget. Nothing is sent after this raises."""
    if planned > budget["max_rows_per_request"]:
        raise BudgetError(f"one request would return up to {planned} rows; the limit is {budget['max_rows_per_request']}")
    used = spent(log, now, budget["window_hours"])
    if used["points"] + planned > budget["max_points_per_window"] or used["requests"] + 1 > budget["max_requests_per_window"]:
        oldest = log.loc[log["when"] > now - pd.Timedelta(hours=budget["window_hours"]), "when"].min()
        raise BudgetError(f"budget reached: {used['points']:,} points and {used['requests']} requests in the last "
                          f"{budget['window_hours']} hours; the next request needs {planned:,}. Run again after "
                          f"{(oldest + pd.Timedelta(hours=budget['window_hours'])).ceil('min')}")


def charge(log_file: Path, row: dict) -> None:
    """Append one request to the log. Written before the response is used, so a crash cannot hide a pull."""
    log_file.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([row])[LOG_COLUMNS].to_csv(log_file, mode="a", header=not log_file.exists(), index=False)


def series_file(store_dir: Path, sid: str) -> Path:
    return store_dir / f"{sid}.parquet"


def read(store_dir: Path, sid: str) -> pd.DataFrame:
    f = series_file(store_dir, sid)
    return pd.read_parquet(f) if f.exists() else pd.DataFrame(columns=SERIES_COLUMNS)


def append(store_dir: Path, sid: str, obs: pd.DataFrame, pulled_at: pd.Timestamp) -> tuple[int, pd.DataFrame]:
    """Add the dates that are not stored yet. A stored value is never overwritten: dates whose value now differs
    are returned as restatements (date, stored, now) for the caller to log. Returns (rows added, restatements)."""
    new = obs[["date", "value"]].dropna(subset=["value"]).drop_duplicates("date", keep="last")
    new = new.assign(date=pd.to_datetime(new["date"]), pulled_at=pulled_at)
    old = read(store_dir, sid)
    both = new.merge(old[["date", "value"]], on="date", suffixes=("", "_stored"))
    changed = both[(both["value"] - both["value_stored"]).abs() > TOLERANCE]
    restated = changed.rename(columns={"value_stored": "stored", "value": "now"})[["date", "stored", "now"]]
    added = new[~new["date"].isin(old["date"])]
    if not added.empty:
        store_dir.mkdir(parents=True, exist_ok=True)
        f = series_file(store_dir, sid)
        tmp = f.with_suffix(".tmp")
        out = added[SERIES_COLUMNS] if old.empty else pd.concat([old, added[SERIES_COLUMNS]], ignore_index=True)
        out.sort_values("date").reset_index(drop=True).to_parquet(tmp, index=False)
        tmp.replace(f)
    return len(added), restated


def missing_windows(store_dir: Path, sid: str, start: pd.Timestamp, end: pd.Timestamp, max_rows: int,
                    overlap_days: int = 10) -> list[tuple[pd.Timestamp, pd.Timestamp]]:
    """What is still to pull for one series: everything when nothing is stored, otherwise from overlap_days before
    the last stored date, so a late correction of the newest values is seen."""
    old = read(store_dir, sid)
    if not old.empty:
        start = max(start, old["date"].max() - pd.Timedelta(days=overlap_days))
    return windows(start, end, max_rows)


def daily_part(obs: pd.DataFrame, steady: int = 20, max_gap_days: int = 7) -> pd.DataFrame:
    """The observations from the date a series becomes daily. Many index series are month-end values for their first
    years: those are dropped, because a model on daily values cannot use a figure that moves once a month. The start
    is the first observation whose next `steady` observations each follow within `max_gap_days` calendar days, so a
    single long gap later on does not cut the history. A series that is never daily comes back whole."""
    if len(obs) <= steady:
        return obs
    obs = obs.sort_values("date").reset_index(drop=True)
    ahead = obs["date"].diff().dt.days.shift(-1)                       # days to the next observation
    longest_ahead = ahead[::-1].rolling(steady, min_periods=steady).max()[::-1]
    ok = longest_ahead <= max_gap_days
    return obs.loc[ok.idxmax():].reset_index(drop=True) if ok.any() else obs
