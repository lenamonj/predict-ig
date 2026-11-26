import time
from pathlib import Path

import pandas as pd


def cache_file(cache_dir: Path, source: str, sid: str) -> Path:
    safe = sid.replace("^", "_")
    return cache_dir / f"{source}_{safe}.parquet"


def is_fresh(f: Path, max_age_hours: float) -> bool:
    # a maximum age of 0 means never reuse: on Windows a file written a moment ago can carry a time stamp slightly ahead of the clock
    return max_age_hours > 0 and f.exists() and (time.time() - f.stat().st_mtime) < max_age_hours * 3600


def read(f: Path) -> pd.DataFrame:
    return pd.read_parquet(f)


def write(df: pd.DataFrame, f: Path) -> None:
    f.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(f)
