import os

import pandas as pd
from dotenv import load_dotenv
from fredapi import Fred

from ig_oas.config import ROOT


class FredError(RuntimeError):
    pass


def get_client() -> Fred:
    load_dotenv(ROOT / ".env")
    key = os.environ.get("FRED_API_KEY")
    if not key:
        raise FredError("FRED_API_KEY is not set in .env")
    return Fred(api_key=key)


def _scrub(msg: str) -> str:
    key = os.environ.get("FRED_API_KEY", "")
    return msg.replace(key, "<FRED_API_KEY>") if key else msg


def _call(sid: str, fn, *args, **kwargs):
    # Re-raise with the series ID only, so a URL carrying the key never reaches a log
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        raise FredError(f"FRED request failed for {sid}: {type(e).__name__}: {_scrub(str(e))[:200]}") from None


def fetch_latest(client: Fred, sid: str) -> pd.DataFrame:
    """Latest-vintage observations as a frame with columns date, value."""
    s = _call(sid, client.get_series, sid).dropna()
    if s.empty:
        raise FredError(f"FRED returned no data for {sid}")
    return pd.DataFrame({"date": pd.to_datetime(s.index), "value": s.to_numpy(dtype=float)})
