import numpy as np
import pandas as pd
import pytest

from ig_oas.data.load import _lagged
from ig_oas.data.panel import add_derived, build_panel, ffill_limits, on_calendar, trading_calendar


def test_calendar_is_nyse():
    cal = trading_calendar("2024-12-23", pd.Timestamp("2024-12-31"))
    assert pd.Timestamp("2024-12-25") not in cal
    assert pd.Timestamp("2024-12-24") in cal


def test_on_calendar_forward_fills_from_release():
    released = pd.Series([1.0, 2.0], index=pd.to_datetime(["2024-01-03", "2024-01-06"]))  # 01-06 is a Saturday
    cal = pd.bdate_range("2024-01-02", "2024-01-09")
    s = on_calendar(released, cal)
    assert np.isnan(s.loc["2024-01-02"])
    assert s.loc["2024-01-05"] == 1.0
    assert s.loc["2024-01-08"] == 2.0


def test_lag_rule_shifts_release():
    obs = pd.DataFrame({"date": pd.to_datetime(["2024-01-01"]), "value": [5.0]})
    assert _lagged(obs, 46).index[0] == pd.Timestamp("2024-02-16")


def test_derived_realized_vol_only_before_move_starts():
    idx = pd.bdate_range("2020-01-01", periods=60)
    move = pd.Series(np.nan, index=idx)
    move.iloc[40:] = 100.0
    move.iloc[50] = np.nan
    dgs10 = pd.Series(np.linspace(1, 2, 60), index=idx)
    p = add_derived(pd.DataFrame({"^MOVE": move, "DGS10": dgs10}),
                    {"RV": {"op": "coalesce_realized_vol", "inputs": ["^MOVE", "DGS10"], "window": 20}})
    assert p["RV"].iloc[30] > 0  # realized vol before MOVE starts
    assert np.isnan(p["RV"].iloc[50])  # no backfill after MOVE starts
    assert p["RV"].iloc[45] == 100.0


def test_on_calendar_ffill_limit_blanks_stale_values():
    released = pd.Series([1.0, 2.0], index=pd.to_datetime(["2024-01-02", "2024-01-20"]))
    cal = pd.bdate_range("2024-01-02", "2024-01-24")
    s = on_calendar(released, cal, ffill_limit_days=5)
    assert s.loc["2024-01-05"] == 1.0  # 3 calendar days after the release
    assert np.isnan(s.loc["2024-01-10"])  # 8 days after, beyond the limit
    assert s.loc["2024-01-22"] == 2.0
    assert on_calendar(released, cal).loc["2024-01-10"] == 1.0  # no limit: plain forward fill


def test_derived_spread_and_coalesce_over_gap():
    idx = pd.bdate_range("2024-01-01", periods=4)
    p = pd.DataFrame({"DBAA": [5.0] * 4, "DGS30": [4.0, np.nan, np.nan, 4.2], "DGS20": [3.9, 3.8, 3.7, 3.6]}, index=idx)
    out = add_derived(p, {"LTY": {"op": "coalesce", "inputs": ["DGS30", "DGS20"]},
                          "BAA_LT": {"op": "spread", "inputs": ["DBAA", "LTY"]}})
    assert out["LTY"].tolist() == [4.0, 3.8, 3.7, 4.2]
    assert out["BAA_LT"].tolist() == pytest.approx([1.0, 1.2, 1.3, 0.8])


def test_ffill_limits_reads_series_map_and_build_panel_applies_them():
    assert ffill_limits({"A": {"ffill_limit_days": 10}, "B": {"lag_days": 0}}) == {"A": 10}
    cal = pd.bdate_range("2024-01-02", "2024-01-24")
    rel = {"A": pd.Series([1.0], index=pd.to_datetime(["2024-01-02"])),
           "B": pd.Series([2.0], index=pd.to_datetime(["2024-01-02"]))}
    p = build_panel(rel, cal, {}, ffill_limits={"A": 5})
    assert np.isnan(p.loc["2024-01-24", "A"]) and p.loc["2024-01-24", "B"] == 2.0
