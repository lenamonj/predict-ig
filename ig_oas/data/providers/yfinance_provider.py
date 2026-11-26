"""Yahoo Finance, for the home machine only. With `input_source: bloomberg` in config/settings.yaml (the work machine)
this module refuses to pull anything: the four index series come from Bloomberg files instead."""
import warnings

import pandas as pd

from ig_oas.config import load_settings


class YFinanceError(RuntimeError):
    pass


def fetch(ticker: str, start: str = "1980-01-01") -> pd.DataFrame:
    """Adjusted daily close as a frame with columns date, value. Refuses unless the inputs come from the home sources."""
    source = load_settings()["input_source"]
    if source != "home":
        raise YFinanceError(f"Yahoo Finance is switched off: input_source is {source}, so {ticker} is read from Bloomberg files, never from Yahoo")
    import yfinance as yf                                   # loaded only where it is used: the home machine

    with warnings.catch_warnings():
        # yfinance emits pandas deprecation warnings on every call; they are not ours to fix
        warnings.simplefilter("ignore", category=DeprecationWarning)
        warnings.simplefilter("ignore", category=FutureWarning)
        df = yf.download(ticker, start=start, auto_adjust=True, progress=False, multi_level_index=False)
    if df is None or df.empty or "Close" not in df:
        raise YFinanceError(f"yfinance returned no data for {ticker}")
    s = df["Close"].dropna()
    return pd.DataFrame({"date": pd.to_datetime(s.index).tz_localize(None), "value": s.to_numpy(dtype=float)})
