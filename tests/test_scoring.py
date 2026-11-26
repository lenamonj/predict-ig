import numpy as np
import pandas as pd
import pytest

from ig_oas.scoring.scorecard import composite, theme_scores

ZCFG = {"window": 50, "min_periods": 10, "clip": 3.0}
FACTORS = [
    {"id": "X1", "theme": "A", "weight": 2.0},
    {"id": "X2", "theme": "A", "weight": 1.0},
    {"id": "X3", "theme": "A", "weight": 0.0},  # display only
    {"id": "Y1", "theme": "B", "weight": 1.0},
]
THEMES = {"A": {"weight": 3.0}, "B": {"weight": 1.0}}


def test_theme_renormalizes_over_available():
    idx = pd.RangeIndex(3)
    p = pd.DataFrame({"X1": [1.0, 1.0, np.nan], "X2": [-1.0, np.nan, np.nan], "X3": [9.0] * 3, "Y1": [0.0] * 3}, index=idx)
    raw, _ = theme_scores(p, FACTORS, THEMES, ZCFG)
    assert raw.at[0, "A"] == pytest.approx((2 - 1) / 3)
    assert raw.at[1, "A"] == 1.0  # X2 missing: weight renormalizes to X1 alone
    assert np.isnan(raw.at[2, "A"])  # zero-weight X3 never counts


def test_composite_weights_and_renormalization():
    tz = pd.DataFrame({"A": [1.0, np.nan], "B": [-1.0, -1.0]})
    c = composite(tz, THEMES)
    assert c.iloc[0] == pytest.approx((3 - 1) / 4)
    assert c.iloc[1] == -1.0


def test_raw_inputs_expands_nested_derived_columns():
    from ig_oas.scoring.scorecard import raw_inputs
    derived = {"LTY": {"inputs": ["DGS30", "DGS20"]}, "BAA_LT": {"inputs": ["DBAA", "LTY"]}}
    assert raw_inputs({"inputs": ["BAA_LT", "VIXCLS"]}, derived) == ["DBAA", "DGS30", "DGS20", "VIXCLS"]


def test_load_factors_resolves_target():
    from ig_oas.config import load_factors
    lib = {f["id"]: f["inputs"] for f in load_factors("BAA_LT")["factors"]}
    assert lib["A1"] == ["BAA_LT"] and lib["I3"] == ["BAA_LT"] and lib["C1"] == ["DBAA", "DAAA"]
    alt = {f["id"]: f["inputs"] for f in load_factors("BAMLC0A0CM")["factors"]}
    assert alt["A1"] == ["BAMLC0A0CM"] and alt["I1"] == ["BAMLC0A0CM"] and alt["C1"] == lib["C1"]
