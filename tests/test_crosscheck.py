import numpy as np
import pandas as pd

from ig_oas.models import crosscheck as cc
from ig_oas.models import score


def test_raw_rules_at_the_boundaries():
    val = np.array([0.6, 0.0, -0.6, 0.6, -0.6])
    mom = np.array([-0.1, 0.0, 0.1, 0.1, -0.1])
    assert cc.raw_valuation(val).tolist() == [1, -1, -1, 1, -1]
    assert cc.raw_trend(mom).tolist() == [1, 1, -1, -1, 1]
    assert cc.raw_gate(val, mom).tolist() == [1, 0, -1, 0, 0]


def test_features_use_only_the_past():
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2000-01-03", periods=3000)
    s = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.01, 3000))), index=idx)
    changed = s.copy()
    changed.iloc[2000:] *= 2.0
    assert cc.val_z(s).iloc[:2000].equals(cc.val_z(changed).iloc[:2000])
    assert cc.trend(s, 63).iloc[:2000].equals(cc.trend(changed, 63).iloc[:2000])
    assert cc.val_z(s).iloc[:1259].isna().all() and cc.val_z(s).iloc[1259:].notna().all()


def test_comparators_and_live_gate():
    rng = np.random.default_rng(4)
    idx = pd.bdate_range("1990-01-01", periods=5000)
    baa = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.01, 5000))), index=idx)
    target = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.01, 5000))), index=idx).iloc[1500:]
    dates = score.decision_dates(target.index)
    c = cc.comparators(baa, target, dates, hold=3, trend_window=63)
    assert list(c) == ["always +1", "valuation", "trend", "gate"]
    assert c["always +1"].eq(1).all() and set(c["gate"].unique()) <= {-1, 0, 1} and set(c["trend"].unique()) <= {-1, 1}
    assert c["valuation"].index[0] == dates[dates >= target.index[63]][0]     # starts when the trend exists
    live = cc.live_gate(target, dates, hold=3, trend_window=63)
    assert live.index[0] >= target.index[1259]                                 # needs five years of the target itself
