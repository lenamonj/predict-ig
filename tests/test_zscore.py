import numpy as np
import pandas as pd

from ig_oas.features.zscore import trailing_z


def test_min_periods_and_value():
    s = pd.Series(np.arange(10, dtype=float))
    z = trailing_z(s, window=5, min_periods=3, clip=3.0)
    assert z.iloc[:2].isna().all()
    w = s.iloc[5:10]
    assert z.iloc[9] == (s.iloc[9] - w.mean()) / w.std()


def test_clip():
    s = pd.Series([0.0] * 20 + [1.0, -1.0] * 5 + [1000.0])
    z = trailing_z(s, window=100, min_periods=5, clip=3.0)
    assert z.iloc[-1] == 3.0


def test_trailing_only():
    rng = np.random.default_rng(0)
    s = pd.Series(rng.normal(size=300))
    s2 = s.copy()
    s2.iloc[200:] += 50
    a = trailing_z(s, 100, 50, 3.0)
    b = trailing_z(s2, 100, 50, 3.0)
    pd.testing.assert_series_equal(a.iloc[:200], b.iloc[:200])
