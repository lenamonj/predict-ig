import numpy as np
import pandas as pd
import pytest

from ig_oas.backtest import money
from ig_oas.models import score

IDX = pd.DatetimeIndex(["2020-01-02", "2020-01-03", "2020-01-06", "2020-01-07", "2020-01-08"])   # Thu Fri Mon Tue Wed
OAS = pd.Series([1.00, 1.00, 1.00, 1.10, 1.10], index=IDX)


def test_unit_pnl_counts_carry_by_calendar_days():
    u = money.unit_pnl(OAS, sd=7.0)
    assert u.iloc[0] == 0.0
    assert u.iloc[1] == pytest.approx(100 * 1 / 365)
    assert u.iloc[2] == pytest.approx(100 * 3 / 365)             # the weekend is three days of carry, once
    assert u.iloc[3] == pytest.approx(100 * 1 / 365 - 7.0 * 10)  # 10bp wider costs 70bp
    assert u.iloc[4] == pytest.approx(110 * 1 / 365)


def test_held_position_with_and_without_delay():
    sc = pd.Series([1, -1], index=[IDX[0], IDX[2]])
    assert money.held(sc, IDX, delay=0).tolist() == [1, 1, -1, -1, -1]
    assert money.held(sc, IDX, delay=1).tolist() == [0, 1, 1, -1, -1]


def test_pnl_uses_the_position_at_the_previous_close():
    sc = pd.Series([1, -1], index=[IDX[0], IDX[2]])
    p = money.pnl(sc, OAS, sd=7.0, delay=0)
    assert p.iloc[0] == 0.0 and p.iloc[1] == pytest.approx(100 / 365) and p.iloc[2] == pytest.approx(300 / 365)
    assert p.iloc[3] == pytest.approx(-(100 / 365 - 70.0))       # short from Monday's close: gains 70bp, gives up carry


def test_summary_money_and_drawdown():
    idx = pd.bdate_range("2019-01-01", "2020-12-31")
    daily = pd.Series(1.0, index=idx)
    out = money.summary(daily, idx[0], idx[-1])
    assert out["money_py"] == pytest.approx(len(idx) / ((idx[-1] - idx[0]).days / 365.25)) and out["max_dd"] == 0.0
    daily.iloc[100:110] = -5.0
    assert money.summary(daily, idx[0], idx[-1])["max_dd"] == pytest.approx(-50.0)


def test_drawdown_counts_a_loss_from_the_first_day():
    idx = pd.bdate_range("2020-01-01", periods=3)
    assert money.summary(pd.Series([-3.0, -2.0, 1.0], index=idx), idx[0], idx[-1])["max_dd"] == pytest.approx(-5.0)


def test_calls_table():
    idx = pd.bdate_range("2020-01-01", periods=60)
    oas = pd.Series(np.linspace(1.0, 1.59, 60), index=idx)       # 1bp wider every day
    sc = pd.Series([-1, -1, 1], index=[idx[0], idx[20], idx[40]])
    c = money.calls(sc, oas, sd=7.0, delay=0)
    assert c["score"].tolist() == [-1, 1]
    assert c.loc[0, "start"] == idx[0] and c.loc[0, "end"] == idx[40] and c.loc[0, "right"] and c.loc[0, "money"] > 0
    assert pd.isna(c.loc[1, "end"]) and not c.loc[1, "right"] and c.loc[1, "money"] < 0
    assert c.loc[0, "months"] == pytest.approx(40 / 21)


def test_calls_at_the_delay_of_record_start_one_day_later_and_add_up_to_the_pnl():
    idx = pd.bdate_range("2020-01-01", periods=60)
    oas = pd.Series(np.linspace(1.0, 1.59, 60), index=idx)       # 1bp wider every day
    sc = pd.Series([-1, -1, 1], index=[idx[0], idx[20], idx[40]])
    c = money.calls(sc, oas, sd=7.0, delay=1)
    assert c["start"].tolist() == [idx[0], idx[40]] and c.loc[0, "months"] == pytest.approx(40 / 21)   # a call is named by its decision date
    assert c.loc[0, "oas_change_bp"] == pytest.approx(40.0)      # measured from the close of idx[1] to the close of idx[41]
    daily = money.pnl(sc, oas, 7.0, 1)
    assert c.loc[0, "money"] == pytest.approx(daily.iloc[2:42].sum()) and daily.iloc[:2].eq(0).all()
    assert c["money"].sum() == pytest.approx(daily.sum())


def test_displaced_signal_reference():
    rng = np.random.default_rng(0)
    idx = pd.bdate_range("2000-01-03", periods=5000)
    oas = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.01, 5000))), index=idx)
    dates = score.decision_dates(idx)
    sc = pd.Series(rng.choice([-1, 1], len(dates)), index=dates)
    d = money.displaced(sc, oas, sd=7.0, delay=0, start=idx[0], end=idx[-1])
    assert d["n"] == len(dates) - 23 and 0.02 < d["share_at_or_above"] < 0.98


def test_across_phases_has_one_row_per_offset_and_matches_a_constant_score():
    idx = pd.bdate_range("2010-01-01", periods=1000)
    oas = pd.Series(1.0, index=idx)
    t = money.across_phases(lambda d: pd.Series(1, index=d), idx, idx[0], 21, oas, 7.0, 0, idx[0], idx[-1])
    assert len(t) == 21 and t["n_calls"].eq(1).all() and t["changes_py"].eq(0).all()
    assert t["money_py"].iloc[0] == pytest.approx(money.summary(money.unit_pnl(oas, 7.0), idx[0], idx[-1])["money_py"])
