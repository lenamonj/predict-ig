import numpy as np
import pandas as pd
import pytest

from ig_oas.config import load_challenger_config, load_score_config, load_settings
from ig_oas.models import challenger as C
from ig_oas.models import direction as D
from ig_oas.scoring.scorecard import composite

THEMES = {t: {"weight": 1.0} for t in "ABC"}


def readings(seed=0, start="2000-01-03", end="2012-12-31"):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range(start, end)
    return pd.DataFrame(rng.normal(0, 1, (len(idx), 3)), index=idx, columns=list("ABC"))


def target_led_by(tz, col, horizon=63):
    """A target whose change over the next `horizon` rows equals the reading of `col` today."""
    x, t = tz[col].to_numpy(), np.full(len(tz), 100.0)
    for i in range(horizon, len(t)):
        t[i] = t[i - horizon] + x[i - horizon]
    return pd.Series(t, index=tz.index)


def test_config_values_are_those_of_the_design():
    c = load_challenger_config()
    assert (c["clip_theme"], c["horizon"], c["min_obs"], c["shrink"], c["crisis_floor"]) == ("A", 63, 60, 0.5, 0.75)


def test_one_sided_keeps_cheap_readings_and_missing_values():
    tz = pd.DataFrame({"A": [1.5, -0.7, np.nan, 0.0], "B": [2.0, -2.0, 1.0, 1.0]})
    out = C.one_sided(tz, "A")
    assert out["A"].tolist()[:2] == [0.0, -0.7] and np.isnan(out["A"][2]) and out["A"][3] == 0.0
    assert out["B"].equals(tz["B"]) and tz["A"][0] == 1.5                       # other themes and the input untouched


def test_fit_weights_finds_the_feature_that_carries_the_signal():
    rng = np.random.default_rng(1)
    X = rng.normal(0, 1, (400, 3))
    y = (X[:, 1] + rng.normal(0, 0.5, 400) > 0).astype(float)
    w = C.fit_weights(X, y)
    assert np.isclose(w.sum(), 1.0) and (w >= 0).all() and w[1] > 0.8


def test_fit_weights_is_equal_when_every_feature_is_wrong_signed():
    rng = np.random.default_rng(2)
    X = rng.normal(0, 1, (400, 3))
    y = (-X.sum(axis=1) + rng.normal(0, 0.5, 400) > 0).astype(float)
    assert np.allclose(C.fit_weights(X, y), 1 / 3)


def test_weight_path_is_equal_before_the_minimum_and_then_leans_to_the_signal():
    tz = readings()
    w = C.weight_path(tz, target_led_by(tz, "B"), 63, 60, 0.5)
    assert list(w.index.year) == list(range(2000, 2013)) and np.allclose(w.sum(axis=1), 1.0)
    assert np.allclose(w.loc[:"2004-12-31"], 1 / 3)                             # under 60 completed months
    assert (w.loc["2006-01-01":, "B"] > 0.5).all() and (w >= 1 / 6 - 1e-12).all().all()   # half the weight stays equal


def test_weight_path_never_uses_an_outcome_that_is_not_yet_known():
    tz = readings()
    target = target_led_by(tz, "B")
    w = C.weight_path(tz, target, 63, 60, 0.5)
    refit = w.index[8]
    later = target.where(target.index <= refit, target_led_by(tz, "A"))         # a different future, led by A
    again = C.weight_path(tz, later, 63, 60, 0.5)
    pd.testing.assert_frame_equal(w.loc[:refit], again.loc[:refit])
    assert not np.allclose(w.iloc[-1], again.iloc[-1])


def test_weight_path_leaves_unchanged_outcomes_out():
    tz = readings()
    flat = pd.Series(100.0, index=tz.index)
    assert np.allclose(C.weight_path(tz, flat, 63, 60, 0.5), 1 / 3)             # no usable label at all


def test_weighted_composite_with_equal_weights_is_the_plain_composite():
    tz = readings()
    tz.iloc[5, 0] = np.nan                                                      # one theme missing on one date
    equal = pd.DataFrame(1 / 3, index=[tz.index[0]], columns=tz.columns)
    pd.testing.assert_series_equal(C.weighted_composite(tz, equal), composite(tz, THEMES), check_exact=False)


def test_weighted_composite_uses_the_latest_refit_on_or_before_each_date():
    tz = readings()
    w = pd.DataFrame([[1.0, 0.0, 0.0], [0.0, 1.0, 0.0]], index=[tz.index[0], tz.index[100]], columns=tz.columns)
    out = C.weighted_composite(tz, w)
    assert out.iloc[99] == tz["A"].iloc[99] and out.iloc[100] == tz["B"].iloc[100]


def test_with_factors_adds_a_theme_and_leaves_the_frozen_themes_alone(frozen_panel):
    panel, settings, cfg, news = frozen_panel, load_settings(), load_score_config()["composite"], load_challenger_config()["news"]
    frozen = D.run(panel, settings, cfg)
    same = C.with_factors(panel, settings, cfg, [], {})
    pd.testing.assert_series_equal(same["composite"], frozen["composite"], check_exact=True)
    with pytest.raises(KeyError):
        C.with_factors(panel, settings, cfg, news["factors"], news["theme"])    # the news inputs are not in the panel
    rng = np.random.default_rng(0)
    wide = panel.assign(SF_NEWS=rng.normal(0, 1, len(panel)), EPU_D=np.exp(rng.normal(4, 0.5, len(panel))))
    res = C.with_factors(wide, settings, cfg, news["factors"], news["theme"])
    assert sum(1 for f in res["library"]["factors"] if f["weight"] > 0) == news["live_factors"] == 24
    old = list(frozen["theme_z"].columns)
    assert list(res["theme_z"].columns) == old + ["N"] and res["theme_z"][old].equals(frozen["theme_z"][old])
    assert not res["composite"].equals(frozen["composite"])


def test_build_c1_equals_the_composite_wherever_valuation_is_not_rich():
    tz = readings()
    out = C.build(tz, THEMES, target_led_by(tz, "B"), load_challenger_config())
    plain = composite(tz, THEMES)
    cheap = tz["A"] <= 0
    pd.testing.assert_series_equal(out["c1"][cheap], plain[cheap])
    assert (out["c1"][~cheap] < plain[~cheap]).all() and set(out) == {"c1", "c2", "weights"}
