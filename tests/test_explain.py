import numpy as np
import pandas as pd
import pytest

from ig_oas import explain
from ig_oas.config import load_score_config, load_settings
from ig_oas.features.zscore import trailing_z
from ig_oas.models import direction as D
from ig_oas.scoring.scorecard import composite, compute_factors, theme_scores

Z = {"window": 250, "min_periods": 60, "clip": 3.0}
LIB = {"themes": {"A": {"name": "Valuation", "weight": 1.0}, "B": {"name": "Volatility", "weight": 1.0}},
       "factors": [{"id": "A1", "theme": "A", "name": "Spread level", "inputs": ["X", "Y"], "combine": "spread", "steps": [{"op": "level"}], "sign": -1, "weight": 3},
                   {"id": "B1", "theme": "B", "name": "VIX level", "inputs": ["V"], "combine": "single", "steps": [{"op": "level"}], "sign": -1, "weight": 1},
                   {"id": "B2", "theme": "B", "name": "VIX impulse", "inputs": ["V"], "combine": "single", "steps": [{"op": "diff", "n": 21}], "sign": 1, "weight": 2},
                   {"id": "B9", "theme": "B", "name": "Switched off", "inputs": ["V"], "combine": "single", "steps": [{"op": "level"}], "sign": 1, "weight": 0}]}


def result(seed=0):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2020-01-01", periods=600)
    panel = pd.DataFrame({k: np.cumsum(rng.normal(0, 1, 600)) + 50 for k in "XYV"}, index=idx)
    out = compute_factors(LIB["factors"], panel, Z)
    raw, z = theme_scores(out["pressure"], LIB["factors"], LIB["themes"], Z)
    return panel, {"library": LIB, "out": out, "theme_raw": raw, "theme_z": z, "composite": composite(z, LIB["themes"])}


def test_recipe_reads_as_the_definition():
    assert explain.recipe(LIB["factors"][0]) == "X less Y; level"
    assert explain.recipe(LIB["factors"][2]) == "V; 21-day change"
    assert explain.recipe({"inputs": ["^BKX", "^GSPC"], "combine": "ratio", "steps": [{"op": "logdiff", "n": 63}]}) == "^BKX over ^GSPC; 63-day log change"
    assert explain.recipe({"inputs": ["S"], "combine": "single", "steps": [{"op": "dma_gap", "fast": 50, "slow": 200}]}) == "S; 50-day average against the 200-day average"


def test_factor_and_theme_tables_rebuild_the_composite():
    _, res = result()
    asof = res["composite"].index[-1]
    f, t = explain.factor_table(res, asof), explain.theme_table(res, asof)
    assert list(f.index) == ["A1", "B1", "B2"]                                  # the switched-off factor is not shown
    assert np.allclose(f["pressure"], f["z"] * f["sign"]) and f["share of theme"].tolist() == pytest.approx([1.0, 1 / 3, 2 / 3])
    assert t["share of composite"].tolist() == [0.5, 0.5] and list(t["name"]) == ["Valuation", "Volatility"]
    check = explain.rebuild_check(res, asof)
    assert check["largest theme gap"] < 1e-12 and check["composite rebuilt"] == pytest.approx(check["composite"], abs=1e-12)


def test_factor_shares_are_taken_over_the_factors_that_have_a_value():
    _, res = result()
    early = res["composite"].index[70]                                          # the level has its z, the 21-day change not yet
    f = explain.factor_table(res, early)
    assert np.isnan(f.at["B2", "pressure"]) and f.at["B1", "share of theme"] == 1.0 and f.at["B2", "share of theme"] == 0.0
    assert res["theme_raw"].at[early, "B"] == pytest.approx(f.at["B1", "pressure"])


def test_decision_table_shows_the_hold_at_work():
    idx = pd.bdate_range("2026-01-01", "2026-12-31")
    comp = pd.Series(1.0, index=idx)
    comp.loc["2026-03-15":"2026-04-15"] = -1.0                                  # a dip that the hold does not let through
    comp.loc["2026-08-15":] = -1.0
    dates = idx.to_series().groupby(idx.to_period("M")).head(1).index
    t = explain.decision_table(comp, dates, 3)
    assert t.loc["2026-04-01", ["raw call", "score", "held back"]].tolist() == [1, 1, False]      # January's score may change from April
    assert t.at[pd.Timestamp("2026-04-01"), "changed"] and t.at[pd.Timestamp("2026-05-01"), "held back"]   # May wants -1 again but must wait
    assert t["score"].tolist() == [-1, -1, -1, 1, 1, 1, -1, -1, -1, 1, 1, 1] and t["changed"].sum() == 3
    assert t.index[t["held back"]].month.tolist() == [5, 6, 9]                  # the raw call had turned, the hold made it wait
    skipped = explain.decision_table(comp, dates, 3, skip=[pd.Timestamp("2026-04-01")])
    assert skipped.at[pd.Timestamp("2026-04-01"), "score"] == -1 and skipped.at[pd.Timestamp("2026-04-01"), "held back"]


def test_score_periods_are_runs_of_one_score():
    sc = pd.Series([-1, -1, 1, 1, -1], index=pd.to_datetime(["2026-01-02", "2026-02-02", "2026-03-02", "2026-04-01", "2026-05-01"]))
    p = explain.score_periods(sc, pd.Timestamp("2026-05-20"))
    assert p["score"].tolist() == [-1, 1, -1] and p["start"].tolist() == list(pd.to_datetime(["2026-01-02", "2026-03-02", "2026-05-01"]))
    assert p["end"].tolist() == list(pd.to_datetime(["2026-03-02", "2026-05-01", "2026-05-20"]))


def test_zscore_detail_matches_the_model_and_input_table_reads_the_panel():
    panel, res = result()
    d = explain.zscore_detail(res["out"]["raw"]["B1"], Z)
    pd.testing.assert_series_equal(d["z"], trailing_z(res["out"]["raw"]["B1"], 250, 60, 3.0), check_names=False)
    last = d.dropna().iloc[-1]
    assert last["z"] == pytest.approx(np.clip((last["raw"] - last["mean"]) / last["sd"], -3, 3))
    status = pd.DataFrame({"series": ["V", "X"], "last_obs": [panel.index[-1].date(), panel.index[-2].date()]})
    t = explain.input_table(panel, status, ["V", "X"], {"V": {"source": "fred", "lag_days": 0}, "X": {"source": "yfinance", "lag_days": 1}}, panel.index[-1])
    assert t.at["X", "source"] == "yfinance" and t.at["X", "lag, days"] == 1 and t.at["V", "value used"] == panel["V"].iloc[-1]
    here = explain.input_table(panel, status.assign(source="bloomberg"), ["V", "X"], {"V": {"source": "fred", "lag_days": 0}, "X": {"source": "yfinance", "lag_days": 1}}, panel.index[-1])
    assert here["source"].tolist() == ["bloomberg", "bloomberg"]                 # the source of this run, not the home source


def test_the_tables_rebuild_the_real_composite(frozen_panel):
    res = D.run(frozen_panel, load_settings(), load_score_config()["composite"])
    asof = res["composite"].index[-1]
    f, check = explain.factor_table(res, asof), explain.rebuild_check(res, asof)
    assert len(f) == 20 and f["pressure"].notna().all() and set(f["theme"]) == set("ABCDEI")
    assert check["largest theme gap"] < 1e-12 and check["composite rebuilt"] == pytest.approx(check["composite"], abs=1e-12)
