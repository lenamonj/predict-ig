import numpy as np
import pandas as pd
import pytest

from ig_oas.features import transforms as T


@pytest.fixture
def s():
    return pd.Series([1.0, 2.0, 4.0, 3.0, 5.0], index=pd.date_range("2020-01-01", periods=5))


def test_level(s):
    assert T.level(s).equals(s)


def test_diff(s):
    assert T.diff(s, 2).tolist()[2:] == [3.0, 1.0, 1.0]
    assert T.diff(s, 2).iloc[:2].isna().all()


def test_logdiff(s):
    assert T.logdiff(s, 1).iloc[1] == pytest.approx(np.log(2))


def test_rolling_mean(s):
    assert T.rolling_mean(s, 2).iloc[-1] == 4.0
    assert np.isnan(T.rolling_mean(s, 2).iloc[0])


def test_drawdown(s):
    assert T.drawdown(s, 3).iloc[3] == pytest.approx(1 - 3 / 4)
    assert T.drawdown(s, 3).iloc[4] == 0.0


def test_dma_gap(s):
    fast = (3 + 5) / 2
    slow = (4 + 3 + 5) / 3
    assert T.dma_gap(s, 2, 3).iloc[-1] == pytest.approx((fast - slow) / slow)


def test_combine():
    a = pd.Series([3.0, 4.0])
    b = pd.Series([1.0, 2.0])
    assert T.combine("single", [a]).tolist() == [3.0, 4.0]
    assert T.combine("spread", [a, b]).tolist() == [2.0, 2.0]
    assert T.combine("ratio", [a, b]).tolist() == [3.0, 2.0]
    # a missing input leaves the combined value missing
    assert np.isnan(T.combine("spread", [a, pd.Series([np.nan, 1.0])]).iloc[0])
    with pytest.raises(ValueError, match="unknown combine op"):
        T.combine("mean", [a, b])


def test_apply_steps(s):
    out = T.apply_steps(s, [{"op": "rolling_mean", "n": 2}, {"op": "diff", "n": 1}])
    assert out.iloc[-1] == pytest.approx(4.0 - 3.5)


def test_transforms_trailing_only(s):
    # changing the last value never changes earlier outputs
    s2 = s.copy()
    s2.iloc[-1] = 100.0
    for steps in ([{"op": "diff", "n": 1}], [{"op": "rolling_mean", "n": 3}], [{"op": "dma_gap", "fast": 2, "slow": 3}]):
        a, b = T.apply_steps(s, steps), T.apply_steps(s2, steps)
        pd.testing.assert_series_equal(a.iloc[:-1], b.iloc[:-1])
