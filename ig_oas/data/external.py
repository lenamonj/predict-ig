"""Readers for the external research files of the news study (data/external/, never in git).

Each reader returns a float series indexed by the date the value describes. `available` moves a series to the
dates on which its values could be used.
"""
from pathlib import Path

import pandas as pd

from ig_oas.data.panel import on_calendar


class ExternalDataError(Exception):
    pass


def sf_news(path: Path) -> pd.Series:
    """San Francisco Fed Daily News Sentiment Index (sheet Data: date, News Sentiment)."""
    df = pd.read_excel(path, sheet_name="Data")
    if list(df.columns) != ["date", "News Sentiment"]:
        raise ExternalDataError(f"{path}: unexpected columns {list(df.columns)}")
    return pd.Series(df["News Sentiment"].to_numpy(dtype=float), index=pd.DatetimeIndex(df["date"]), name="SF_NEWS").dropna()


def epu_daily(path: Path) -> pd.Series:
    """Daily news-based economic policy uncertainty (columns day, month, year, daily_policy_index; a text footer may follow)."""
    df = pd.read_csv(path)
    if list(df.columns) != ["day", "month", "year", "daily_policy_index"]:
        raise ExternalDataError(f"{path}: unexpected columns {list(df.columns)}")
    df = df[pd.to_numeric(df["day"], errors="coerce").notna()]
    index = pd.to_datetime({"year": df["year"].astype(int), "month": df["month"].astype(int), "day": df["day"].astype(int)})
    return pd.Series(df["daily_policy_index"].to_numpy(dtype=float), index=pd.DatetimeIndex(index), name="EPU_D").dropna()


def epu_historical(path: Path) -> pd.Series:
    """Monthly historical policy uncertainty from 1900 (sheet Historical EPU: Year, Month, index; a source line follows)."""
    df = pd.read_excel(path, sheet_name="Historical EPU")
    df = df[pd.to_numeric(df.iloc[:, 0], errors="coerce").notna()]
    index = pd.to_datetime({"year": df.iloc[:, 0].astype(int), "month": df.iloc[:, 1].astype(int), "day": 1})
    return pd.Series(df.iloc[:, 2].to_numpy(dtype=float), index=pd.DatetimeIndex(index), name="EPU_HIST").dropna()


def splice(*vintages: pd.Series) -> pd.Series:
    """Earliest-vintage-first splice: each later series only adds the dates after the previous one ends."""
    out = vintages[0]
    for later in vintages[1:]:
        out = pd.concat([out, later[later.index > out.index[-1]]])
    return out


def available(s: pd.Series, lag_days: int, cal: pd.DatetimeIndex) -> pd.Series:
    """The series on a trading calendar, each value usable from its own date plus lag_days calendar days."""
    return on_calendar(s.set_axis(s.index + pd.Timedelta(days=lag_days)), cal).rename(s.name)
