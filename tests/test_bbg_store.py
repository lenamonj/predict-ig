import pandas as pd
import pytest

from ig_oas.data import bbg_store as B

BUDGET = {"window_hours": 24, "max_points_per_window": 10_000, "max_rows_per_request": 4_000, "max_requests_per_window": 5}
T = pd.Timestamp


def test_windows_cover_the_range_once_and_respect_the_row_limit():
    w = B.windows(T("1996-12-31"), T("2026-11-25"), 4_000)
    assert w[0][0] == T("1996-12-31") and w[-1][1] == T("2026-11-25") and len(w) == 2
    assert all(B.planned_rows(a, b) <= 4_000 for a, b in w)
    assert sum(B.planned_rows(a, b) for a, b in w) == B.planned_rows(T("1996-12-31"), T("2026-11-25"))
    assert all(nxt[0] > prev[1] for prev, nxt in zip(w, w[1:]))
    assert B.windows(T("2026-11-21"), T("2026-11-22"), 4_000) == []          # a weekend holds nothing to pull


def test_the_budget_stops_a_request_before_it_is_sent(tmp_path):
    log_file, now = tmp_path / "usage_log.csv", T("2026-12-01 18:00")
    row = {"when": now - pd.Timedelta(hours=2), "mode": "backfill", "series": "X", "ticker": "X Index", "field": "PX_LAST",
           "start": "1996-12-31", "end": "2012-04-30", "planned": 4_000, "rows": 3_900}
    B.charge(log_file, row)
    B.charge(log_file, {**row, "when": now - pd.Timedelta(hours=1)})
    log = B.read_log(log_file)
    assert B.spent(log, now, 24) == {"points": 8_000, "requests": 2}          # charged the planned rows, not the returned ones
    B.check(log, now, 2_000, BUDGET)
    with pytest.raises(B.BudgetError, match="Run again after 2026-12-02 16:00"):
        B.check(log, now, 2_001, BUDGET)
    with pytest.raises(B.BudgetError, match="one request"):
        B.check(log, now, 4_001, BUDGET)
    assert B.spent(log, now + pd.Timedelta(hours=23), 24) == {"points": 0, "requests": 0}   # the window rolls off
    for _ in range(3):
        B.charge(log_file, {**row, "planned": 1, "rows": 1})
    with pytest.raises(B.BudgetError, match="5 requests"):
        B.check(B.read_log(log_file), now, 1, BUDGET)


def test_append_never_overwrites_and_reports_restatements(tmp_path):
    first = pd.DataFrame({"date": pd.to_datetime(["2026-11-20", "2026-11-23"]), "value": [0.80, 0.82]})
    assert B.append(tmp_path, "S", first, T("2026-11-23 18:00"))[0] == 2
    second = pd.DataFrame({"date": pd.to_datetime(["2026-11-23", "2026-11-24", "2026-11-25"]), "value": [0.83, 0.84, None]})
    added, restated = B.append(tmp_path, "S", second, T("2026-11-25 18:00"))
    assert added == 1 and restated.to_dict("records") == [{"date": T("2026-11-23"), "stored": 0.82, "now": 0.83}]
    stored = B.read(tmp_path, "S")
    assert stored["value"].tolist() == [0.80, 0.82, 0.84] and stored["date"].is_monotonic_increasing
    assert B.append(tmp_path, "S", second, T("2026-11-26 18:00"))[0] == 0


def test_daily_part_drops_the_monthly_years_and_survives_a_later_gap():
    monthly = pd.date_range("1989-06-30", "2000-07-31", freq="ME")
    daily = pd.bdate_range("2000-08-15", "2026-11-24")
    daily = daily[(daily < "2011-03-01") | (daily > "2011-03-25")]              # a three-week hole years later
    obs = pd.DataFrame({"date": monthly.append(daily), "value": 1.0})
    part = B.daily_part(obs)
    assert part["date"].iloc[0] == T("2000-08-15") and len(part) == len(daily)
    assert len(B.daily_part(obs.iloc[:len(monthly)])) == len(monthly)            # never daily: returned whole
    weekly = pd.DataFrame({"date": pd.date_range("2003-01-01", periods=300, freq="W"), "value": 1.0})
    assert len(B.daily_part(weekly)) == 300 and len(B.daily_part(obs.iloc[-5:])) == 5


def test_missing_windows_restart_just_before_the_last_stored_date(tmp_path):
    assert B.missing_windows(tmp_path, "S", T("1996-12-31"), T("2026-11-25"), 4_000) == B.windows(T("1996-12-31"), T("2026-11-25"), 4_000)
    B.append(tmp_path, "S", pd.DataFrame({"date": pd.to_datetime(["2026-11-20"]), "value": [1.0]}), T("2026-11-20 18:00"))
    assert B.missing_windows(tmp_path, "S", T("1996-12-31"), T("2026-11-25"), 4_000) == [(T("2026-11-10"), T("2026-11-25"))]
