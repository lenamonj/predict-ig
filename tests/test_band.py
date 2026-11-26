"""The neutral zone on made-up series: the three-state rule, the study and the rule that picks a threshold."""
import numpy as np
import pandas as pd
import pytest

from ig_oas.backtest import band_study as B
from ig_oas.backtest import challenger_eval as E
from ig_oas.config import load_challenger_config, load_score_config
from ig_oas.models import score

CFG, BAND = load_score_config(), load_challenger_config()["band"]
END = pd.Timestamp("2015-12-31")


def test_band_states_enter_keep_and_leave():
    c = np.array([0.0, 0.3, 0.5, 0.3, 0.21, 0.19, -0.1, -0.41, -0.3, -0.2, 0.45, np.nan])[:-1]
    assert score.band_states(c, 0.4, 0.2).tolist() == [0, 0, -1, -1, -1, 0, 0, 1, 1, 0, -1]
    assert score.band_states(np.array([0.5, -0.5]), 0.4, 0.2).tolist() == [-1, 1]              # straight across the zone
    assert score.band_states(np.array([0.4, -0.4, 0.2]), 0.4, 0.2).tolist() == [0, 0, 0]        # a threshold is not crossed by touching it
    with pytest.raises(ValueError):
        score.band_states(c, 0.2, 0.4)


def test_band_score_keeps_the_hold_and_reduces_to_the_frozen_rule_with_no_zone():
    dates = pd.bdate_range("2020-01-01", periods=8, freq="BMS")
    comp = pd.Series([0.5, 0.1, -0.5, -0.5, -0.5, 0.0, 0.0, 0.0], index=dates)
    held = score.band_score_on(comp, dates, 3, 0.4, 0.2)
    assert held.tolist() == [-1, -1, -1, 1, 1, 1, 0, 0]                    # -1 must stand three dates before 0 or +1 can follow
    nonzero = comp.where(comp != 0, -0.01)
    assert score.band_score_on(nonzero, dates, 3, 0.0, 0.0).equals(score.score_on(nonzero, dates, 3))
    assert score.band_score_on(comp, dates, 3, 0.4, 0.2, skip=[dates[3]]).tolist() == [-1, -1, -1, -1, 1, 1, 1, 0]   # a skipped date decides nothing


def test_config_is_the_design():
    assert BAND["enter"] == [0.25, 0.40, 0.55, 0.80] and BAND["leave_ratio"] == 0.5 and (BAND["phases_min"], BAND["min_calls"]) == (16, 20)
    assert [round(e / BAND["composite_sd"] * 4) / 4 for e in BAND["enter"]] == [0.5, 0.75, 1.0, 1.5]       # the z thresholds Jeff named


@pytest.fixture(scope="module")
def made_up():
    rng = np.random.default_rng(4)
    index = pd.bdate_range("2003-01-01", "2016-06-30", name="date")
    target = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.012, len(index)))) * 1.2, index=index)
    composite = pd.Series(np.sin(np.arange(len(index)) / 150.0) * 0.7, index=index) + pd.Series(rng.normal(0, 0.3, len(index)), index=index).rolling(30).mean().fillna(0)
    return composite, target + 0.5, target


def test_the_study_measures_the_frozen_rule_as_the_evidence_does(made_up):
    composite, baa_lt, target = made_up
    ph = B.phases(composite, baa_lt, target, CFG, BAND["enter"], BAND["leave_ratio"], None, END)
    assert len(ph) == 21 * 5 and set(ph["rule"]) == {B.FROZEN, "enter 0.25", "enter 0.40", "enter 0.55", "enter 0.80"}
    frozen = ph[ph["rule"] == B.FROZEN].set_index("offset")
    reference = E.phase_periods(composite, baa_lt, target, CFG, None, END).set_index("offset")
    assert np.allclose(frozen["money_py"], reference["all"]) and np.allclose(frozen["crisis"], reference["crisis"])
    assert (frozen["neutral"] < 0.01).all()                                 # the frozen rule is never at 0 once it has a score
    table = B.summary(ph)
    assert table.index[0] == B.FROZEN and table["neutral"].is_monotonic_increasing     # a wider zone is neutral more often
    assert np.isnan(table.at[B.FROZEN, "ratio_above"]) and table["ratio_above"].dropna().between(0, 21).all()
    monthly = B.first_of_month(composite, baa_lt, target, CFG, BAND["enter"], BAND["leave_ratio"], None, END)
    assert list(monthly.index) == list(table.index) and monthly.at["enter 0.80", "neutral"] > monthly.at["enter 0.25", "neutral"]


def test_choose_takes_the_best_qualifying_threshold_or_none():
    table = pd.DataFrame({"ratio": [0.80, 0.90, 1.10, 1.30, 0.70], "crisis": [1000.0, 900.0, 800.0, 700.0, 990.0],
                          "n_calls": [40, 30, 25, 8, 30], "ratio_above": [np.nan, 18, 16, 21, 3]},
                         index=[B.FROZEN, "enter 0.25", "enter 0.40", "enter 0.55", "enter 0.80"])
    chosen, checks = B.choose(table, BAND, 0.75)
    assert chosen == "enter 0.40"                                           # 0.55 has the best ratio but too few calls and too little crisis money
    assert checks["qualifies"].tolist() == [True, True, False, False]
    assert not checks.at["enter 0.55", "keeps the 2007-2009 money"] and not checks.at["enter 0.55", "enough calls"]
    assert not checks.at["enter 0.80", "return to risk above in enough phases"]
    none, _ = B.choose(table.assign(ratio_above=[np.nan, 15, 15, 15, 15]), BAND, 0.75)
    assert none is None
