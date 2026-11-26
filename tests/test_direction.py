import numpy as np
import pandas as pd

from ig_oas.config import load_score_config, load_settings
from ig_oas.models import direction as D

CFG = {"target": "BAA_LT", "themes_off": [], "factors_off": [], "theme_weight": 1.0}


def test_direction_library_resolves_the_target_and_keeps_the_priors():
    lib = D.direction_library(CFG)
    ids = {f["id"]: f for f in lib["factors"]}
    assert ids["A1"]["inputs"] == ["BAA_LT"] and ids["I1"]["inputs"] == ["BAA_LT"] and ids["C1"]["inputs"] == ["DBAA", "DAAA"]
    assert ids["A1"]["weight"] == 3 and ids["B2"]["weight"] == 2 and ids["E6"]["weight"] == 1 and len(ids) == 20


def test_direction_library_switches_themes_and_factors_off():
    lib = D.direction_library({**CFG, "themes_off": ["E"], "factors_off": ["B1"], "theme_weight": 2.0})
    ids = {f["id"]: f for f in lib["factors"]}
    assert ids["B1"]["weight"] == 0 and all(f["weight"] == 0 for f in lib["factors"] if f["theme"] == "E") and ids["B2"]["weight"] == 2
    assert {t: v["weight"] for t, v in lib["themes"].items()} == {"A": 2.0, "B": 2.0, "C": 2.0, "D": 2.0, "E": 0, "I": 2.0}


def test_binary_call_mapping():
    c = pd.Series([np.nan, 0.3, -0.3, 0.0, 2.0])
    out = D.binary_call(c)
    assert np.isnan(out.iloc[0]) and out.iloc[1:].tolist() == [-1.0, 1.0, 1.0, -1.0]


def test_run_on_frozen_panel(frozen_panel):
    res = D.run(frozen_panel, load_settings(), load_score_config()["composite"])
    assert list(res["theme_z"].columns) == ["A", "B", "C", "D", "E", "I"]
    assert res["composite"].first_valid_index() <= pd.Timestamp("1996-01-31")
    assert set(res["call"].dropna().unique()) <= {-1.0, 1.0}
