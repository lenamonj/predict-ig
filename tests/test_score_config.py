import hashlib
import json

import numpy as np
import pandas as pd
import pytest

from ig_oas.config import ROOT, load_score_config, load_settings
from ig_oas.data import target_store
from ig_oas.models import direction as D

PIN = json.loads((ROOT / "config" / "composite_pin.json").read_text(encoding="utf-8"))


def library_hash() -> str:
    """Hash of everything in the configuration that defines the composite: factors, themes, z-scores, derived columns."""
    settings = load_settings()
    lib = D.direction_library(load_score_config()["composite"])
    spec = {"factors": lib["factors"], "themes": lib["themes"], "zscore": settings["zscore"], "derived": settings["derived"]}
    return hashlib.sha256(json.dumps(spec, sort_keys=True).encode("utf-8")).hexdigest()


def test_score_config_values():
    c = load_score_config()
    assert (c["target"], c["spread_duration"], c["hold"], c["delay"], c["trend_window"], c["phase_step"]) == ("BAMLC0A0CM", 7.0, 3, 1, 63, 21)
    assert (c["dev_end"], c["second_look_start"], c["incomplete_after_days"]) == ("2019-12-31", "2020-01-01", 3)
    assert c["reproduce"] == {"money_py": 366, "ratio": 0.73, "mean_worst_drawdown": -1017, "tolerance": 0.10}
    assert c["composite"] == {"target": "BAA_LT", "themes_off": [], "factors_off": [], "theme_weight": 1.0}


def test_the_library_is_twenty_weighted_factors_in_six_equal_themes():
    lib = D.direction_library(load_score_config()["composite"])
    assert len(lib["factors"]) == 20 and all(f["weight"] > 0 for f in lib["factors"])
    assert {t: v["weight"] for t, v in lib["themes"].items()} == {"A": 1.0, "B": 1.0, "C": 1.0, "D": 1.0, "E": 1.0, "I": 1.0}


def test_the_composite_definition_matches_its_pin():
    """Runs on every machine: any change to a factor, sign, weight, transform, z-score setting or derived column fails here."""
    assert library_hash() == PIN["library_sha256"]


def test_composite_matches_the_pin_taken_before_the_deletions(frozen_panel):
    """Runs only where the frozen snapshot is present (see conftest.frozen_panel)."""
    comp = D.run(frozen_panel, load_settings(), load_score_config()["composite"])["composite"]
    assert hashlib.sha256(comp.to_numpy().tobytes()).hexdigest() == PIN["sha256"] and len(comp) == PIN["rows"]


def test_the_target_history_behind_the_evidence_has_not_changed():
    """Runs only where the stored target history is the one behind the evidence, which begins on the pin's first date:
    the stored OAS to the snapshot date must be the series the evidence used. A machine whose store was started from
    FRED's newest three years holds no evidence history, so the control is reported as skipped there."""
    cfg = load_score_config()
    pin = json.loads((ROOT / "config" / "target_pin.json").read_text(encoding="utf-8"))
    if not target_store.store_file(ROOT / cfg["paths"]["target_store"], pin["series"]).exists():
        pytest.skip("the target store is not on this machine, so this control did not run")
    s = target_store.read(ROOT / cfg["paths"]["target_store"], pin["series"])
    if s.index[0] > pd.Timestamp(pin["first"]):
        pytest.skip(f"the target store on this machine starts on {s.index[0].date()}, after the evidence history begins, so this control did not run")
    s = s.loc[:pin["last"]]
    digest = hashlib.sha256(s.index.to_numpy().astype("datetime64[ns]").astype(np.int64).tobytes() + s.to_numpy(dtype=float).tobytes()).hexdigest()
    assert (len(s), digest) == (pin["rows"], pin["sha256"])
