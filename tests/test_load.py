import pandas as pd
import pytest

from ig_oas import reading
from ig_oas.data import load

SPEC = {"source": "yfinance", "lag_days": 0}


def frame(start, periods):
    return pd.DataFrame({"date": pd.bdate_range(start, periods=periods), "value": [float(i) for i in range(periods)]})


def test_a_yahoo_series_that_lost_its_early_history_stops_the_pull(tmp_path, monkeypatch):
    monkeypatch.setattr(load.yfinance_provider, "fetch", lambda sid: frame("2000-01-03", 30))
    s, st = load.load_yfinance("^X", SPEC, tmp_path, 0)                         # max age 0: every call downloads
    assert len(s) == 30 and st["error"] is None and st["note"] == ""
    monkeypatch.setattr(load.yfinance_provider, "fetch", lambda sid: frame("2000-01-17", 20))
    with pytest.raises(load.TruncationError, match=r"\^X"):
        load.load_yfinance("^X", SPEC, tmp_path, 0)
    assert len(pd.read_parquet(load.cache.cache_file(tmp_path, "yf", "^X"))) == 30   # the cache keeps the full history


def test_a_failed_yahoo_download_is_served_from_cache_and_says_so(tmp_path, monkeypatch):
    monkeypatch.setattr(load.yfinance_provider, "fetch", lambda sid: frame("2000-01-03", 30))
    load.load_yfinance("^X", SPEC, tmp_path, 0)

    def down(sid):
        raise RuntimeError("no connection")

    monkeypatch.setattr(load.yfinance_provider, "fetch", down)
    s, st = load.load_yfinance("^X", SPEC, tmp_path, 0)
    assert len(s) == 30 and st["note"].startswith("STALE") and "no connection" in st["error"]
    status = pd.DataFrame([st, {"series": "DGS10", "last_obs": pd.Timestamp("2000-02-11").date(), "error": None, "note": ""}])
    assert reading.failed_pulls(status, ["^X", "DGS10"]) == ["^X"]
    assert reading.provider_notes(status, ["^X", "DGS10"]) == {"^X": "STALE: download failed, using cache; RuntimeError: no connection"}


def test_a_yahoo_series_with_no_cache_and_no_download_is_reported_missing(tmp_path, monkeypatch):
    def down(sid):
        raise RuntimeError("no connection")

    monkeypatch.setattr(load.yfinance_provider, "fetch", down)
    s, st = load.load_yfinance("^X", SPEC, tmp_path, 0)
    assert s is None and st["note"].startswith("MISSING")


def test_a_pull_that_lacks_a_series_stops_with_its_name_and_the_reason():
    """A new machine has no cache to fall back on: a blocked source must be named, not surface as a KeyError later."""
    series_map = {"DGS10": {"source": "fred", "lag_days": 0}, "^X": SPEC, "^Y": SPEC}
    released = {"DGS10": pd.Series([4.0], index=pd.DatetimeIndex(["2026-11-20"]))}
    status = pd.DataFrame([{"series": "DGS10", "error": None, "note": ""},
                           {"series": "^X", "error": "RuntimeError: no connection", "note": "MISSING: download failed, no cache"},
                           {"series": "^Y", "error": "RuntimeError: no connection", "note": "MISSING: download failed, no cache"}])
    with pytest.raises(load.MissingInputError, match=r"no data for \^X, \^Y: .*no cache.*RuntimeError: no connection"):
        load.require_all(series_map, released, status)
    load.require_all({"DGS10": series_map["DGS10"]}, released, status)           # every series in: nothing is raised
