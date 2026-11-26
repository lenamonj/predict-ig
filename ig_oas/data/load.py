"""Pull every raw series and express it on release time.

Each loader returns (released, status). `released` is a Series indexed by the date the value became
known; the panel forward-fills it onto the trading calendar. `status` is one row of the provider log.
"""
from pathlib import Path

import pandas as pd

from ig_oas.data import bbg_store, cache
from ig_oas.data.providers import fred, yfinance_provider


class TruncationError(RuntimeError):
    pass


class MissingInputError(RuntimeError):
    pass


def require_all(series_map: dict, released: dict[str, pd.Series], status: pd.DataFrame) -> None:
    """Stop when a series has neither a download nor a cache: the panel cannot be built without it."""
    missing = [sid for sid in series_map if sid not in released]
    if missing:
        reason = status.set_index("series")["error"][missing[0]]
        raise MissingInputError(f"no data for {', '.join(missing)}: the download failed and there is no cache ({reason})")


def _fetch_cached(f: Path, fetch, max_age_hours: float, allow_cache_fallback: bool) -> tuple[pd.DataFrame, bool, str | None]:
    """Return (frame, from_cache, error). Fresh cache is reused; a failed fetch falls back to cache if allowed."""
    if cache.is_fresh(f, max_age_hours):
        return cache.read(f), True, None
    try:
        df = fetch()
    except Exception as e:
        if allow_cache_fallback and f.exists():
            return cache.read(f), True, f"{type(e).__name__}: {e}"
        raise
    return df, False, None


def _check_truncation(sid: str, f: Path, new: pd.DataFrame) -> None:
    # A later first date than the cache means the source shortened the series
    if not f.exists():
        return
    old_first = cache.read(f)["date"].min()
    new_first = new["date"].min()
    if new_first > old_first:
        raise TruncationError(f"{sid}: first date moved from {old_first.date()} to {new_first.date()}; source truncated the series")


def _status(sid: str, spec: dict, obs: pd.DataFrame, released: pd.Series, from_cache: bool, error: str | None, note: str = "") -> dict:
    first, last = obs["date"].min(), obs["date"].max()
    return {
        "series": sid,
        "source": spec["source"],
        "n_obs": len(obs),
        "first_obs": first.date(),
        "last_obs": last.date(),
        "last_release": released.index.max().date(),
        "history_years": round((last - first).days / 365.25, 1),
        "from_cache": from_cache,
        "error": error,
        "note": note,
    }


def _lagged(obs: pd.DataFrame, lag_days: int) -> pd.Series:
    """Values indexed by release date. A value whose rule-based release date is after today is not yet known."""
    s = pd.Series(obs["value"].to_numpy(), index=obs["date"] + pd.Timedelta(days=lag_days), name="value")
    s = s[~s.index.duplicated(keep="last")].sort_index()
    return s[s.index <= pd.Timestamp.today().normalize()]


def load_fred(sid: str, spec: dict, client, cache_dir: Path, max_age_hours: float) -> tuple[pd.Series, dict]:
    f = cache.cache_file(cache_dir, "fred", sid)
    obs, from_cache, err = _fetch_cached(f, lambda: fred.fetch_latest(client, sid), max_age_hours, allow_cache_fallback=False)
    if not from_cache:
        _check_truncation(sid, f, obs)
        cache.write(obs, f)
    released = _lagged(obs, spec["lag_days"])
    return released, _status(sid, spec, obs, released, from_cache, err)


def load_yfinance(sid: str, spec: dict, cache_dir: Path, max_age_hours: float) -> tuple[pd.Series | None, dict]:
    f = cache.cache_file(cache_dir, "yf", sid)
    try:
        obs, from_cache, err = _fetch_cached(f, lambda: yfinance_provider.fetch(sid), max_age_hours, allow_cache_fallback=True)
    except Exception as e:
        return None, {"series": sid, "source": "yfinance", "error": f"{type(e).__name__}: {e}", "note": "MISSING: download failed, no cache"}
    if not from_cache:
        _check_truncation(sid, f, obs)
        cache.write(obs, f)
    released = _lagged(obs, spec["lag_days"])
    status = _status(sid, spec, obs, released, from_cache, err)
    if err:
        status["note"] = "STALE: download failed, using cache"
    return released, status


def load_bloomberg(sid: str, spec: dict, store_dir: Path) -> tuple[pd.Series, dict]:
    """One model input from the files scripts/bbg_pull.py wrote: the series named by `bbg`, or the first less the
    second where it names two. Reads parquet only; a file that is not there is a missing input, never a fallback."""
    ids = spec["bbg"] if isinstance(spec["bbg"], list) else [spec["bbg"]]
    parts = [bbg_store.read(store_dir, b) for b in ids]
    empty = [b for b, part in zip(ids, parts) if part.empty]
    if empty:
        raise MissingInputError(f"no Bloomberg data for {sid}: {', '.join(empty)} is not under {store_dir}; run scripts/bbg_pull.py")
    values = parts[0].set_index("date")["value"]
    if len(parts) == 2:
        values = (values - parts[1].set_index("date")["value"]).dropna()             # only dates both series have
    obs = values.rename("value").reset_index()
    released = _lagged(obs, spec["lag_days"])
    # which Bloomberg series it came from goes in its own column: `note` is for something a reader must be told
    return released, {**_status(sid, {**spec, "source": "bloomberg"}, obs, released, False, None), "bbg": " less ".join(ids)}


def load_source(source: str, series_map: dict, settings: dict, client, root: Path) -> tuple[dict[str, pd.Series], pd.DataFrame]:
    """Load every series of one source. Returns ({sid: released}, status frame)."""
    cache_dir = root / settings["paths"]["cache"]
    age = settings["cache_max_age_hours"]
    out, rows = {}, []
    for sid, spec in series_map.items():
        if spec["source"] != source:
            continue
        if source == "fred":
            s, st = load_fred(sid, spec, client, cache_dir, age)
        elif source == "yfinance":
            s, st = load_yfinance(sid, spec, cache_dir, age)
        else:
            raise ValueError(f"unknown source {source} for {sid}")
        if s is not None:
            out[sid] = s
        rows.append(st)
    return out, pd.DataFrame(rows)
