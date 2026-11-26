import numpy as np
import pandas as pd

from ig_oas.models import score


def test_hold_path_three_and_one():
    raw = np.array([1, -1, -1, -1, 1, -1, -1, 1, 1, 1, -1])
    assert score.hold_path(raw, 3).tolist() == [1, 1, 1, -1, -1, -1, -1, 1, 1, 1, -1]
    assert score.hold_path(raw, 1).tolist() == raw.tolist()


def test_decision_dates_are_first_trading_days():
    idx = pd.bdate_range("2020-01-01", "2020-03-31")
    assert list(score.decision_dates(idx)) == list(pd.to_datetime(["2020-01-01", "2020-02-03", "2020-03-02"]))


def test_phase_dates_step_and_offset():
    idx = pd.bdate_range("2020-01-01", periods=100)
    d = score.phase_dates(idx, first=idx[10], step=21, offset=2)
    assert list(d) == [idx[12], idx[33], idx[54], idx[75], idx[96]]


def test_score_is_plus_one_at_zero_and_nan_dates_are_dropped():
    idx = pd.bdate_range("2020-01-01", periods=5)
    comp = pd.Series([0.0, np.nan, 0.5, -0.5, 0.0], index=idx)
    s = score.score_on(comp, idx, hold=1)
    assert list(s.index) == [idx[0], idx[2], idx[3], idx[4]] and s.tolist() == [1, -1, 1, 1]


def test_no_composite_on_any_date_gives_an_empty_score():
    idx = pd.bdate_range("2020-01-01", periods=3)
    assert score.score_on(pd.Series(np.nan, index=idx), idx, hold=3).empty


def test_skipped_date_keeps_the_standing_score_and_the_clock_runs():
    idx = pd.bdate_range("2020-01-01", periods=5)
    comp = pd.Series([-1.0, 1.0, 1.0, 1.0, 1.0], index=idx)
    assert score.score_on(comp, idx, hold=1, skip=[idx[1]]).tolist() == [1, 1, -1, -1, -1]
    assert score.score_on(comp, idx, hold=3, skip=[idx[3]]).tolist() == [1, 1, 1, 1, -1]
