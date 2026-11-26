"""config/bloomberg.yaml: the pull plan stays inside the terminal's limits and the candidate blocks run on the
model's own machinery. Made-up data only; no terminal, no network, no snapshot."""
import math

import numpy as np
import pandas as pd
import pytest

from ig_oas.config import load_bloomberg_config, load_factors, load_score_config, load_series_map, load_settings
from ig_oas.data import bbg_store as B
from ig_oas.data.panel import add_derived
from ig_oas.features.transforms import STEPS
from ig_oas.models import challenger as C
from ig_oas.models import direction as D

TERMINAL_POINTS_A_DAY = 500_000        # the limits Jeff gave on 2026-11-26
TERMINAL_ROWS = 5_000
BBG = load_bloomberg_config()
SERIES = BBG["series"]
FRED = BBG["fred_series"]


def test_ids_are_well_formed_and_a_confirmed_series_says_who_checked_it():
    assert all(sid.startswith("BBG_") and isinstance(spec["confirmed"], bool) for sid, spec in SERIES.items())
    assert all(bool(spec.get("checked")) == spec["confirmed"] for spec in SERIES.values())       # confirmed means checked on the terminal, by name and date
    assert all(spec["ticker"] and spec["field"] for spec in SERIES.values() if spec["confirmed"])
    assert {spec["role"] for spec in SERIES.values()} == {"target", "analytic", "input", "candidate", "display"}
    assert all(len(spec["range"]) == 2 and spec["range"][0] < spec["range"][1] and spec["scale"] > 0 for spec in SERIES.values())
    assert sum(spec["role"] == "target" for spec in SERIES.values()) == 1


def test_every_home_input_has_a_bloomberg_source_or_a_stated_derivation():
    replaced = {spec["replaces"] for spec in SERIES.values() if spec["role"] == "input"}
    assert set(load_series_map()) - replaced == {"T10Y2Y", "T10YIE", "DFF"}      # derived from the pulled series, as FRED does


def test_the_pull_plan_stays_far_inside_the_terminal_limits():
    budget, start, today = BBG["budget"], pd.Timestamp(BBG["history_start"]), pd.Timestamp("2026-11-26")
    assert budget["max_points_per_window"] <= 0.4 * TERMINAL_POINTS_A_DAY and budget["max_rows_per_request"] <= 0.8 * TERMINAL_ROWS
    plan = [w for spec in SERIES.values() for w in B.windows(pd.Timestamp(spec.get("start", BBG["history_start"])), today, budget["max_rows_per_request"])]
    assert all(B.planned_rows(a, b) <= budget["max_rows_per_request"] for a, b in plan)
    backfill = sum(B.planned_rows(a, b) for a, b in plan)
    assert math.ceil(backfill / budget["max_points_per_window"]) == 3            # the whole history takes three evenings
    assert len(plan) <= budget["max_requests_per_window"]
    daily = len(SERIES) * B.planned_rows(today - pd.Timedelta(days=budget["daily_overlap_days"]), today)
    assert daily < 0.001 * TERMINAL_POINTS_A_DAY and len(SERIES) <= budget["max_requests_per_window"]


def test_fred_candidates_state_their_lag_and_whether_they_are_revised():
    assert all(sid.startswith("FRED_") and spec["lag_days"] >= 1 and isinstance(spec["revised"], bool) for sid, spec in FRED.items())
    revised = {sid for sid, spec in FRED.items() if spec["revised"]}
    users = {name for name, b in BBG["blocks"].items() for f in b["factors"] if set(f["inputs"]) & revised}
    assert users == {name for name, b in BBG["blocks"].items() if b.get("run_last")} == {"b6"}   # a revised input only in the block run last
    assert all(set(spec) <= {"series", "lag_days", "ffill_limit_days", "revised", "bbg_fallback", "note"} for spec in FRED.values())


def test_every_input_is_pulled_from_where_the_models_panel_starts():
    panel_start = pd.Timestamp(load_settings()["panel_start"])
    inputs = {sid: spec for sid, spec in SERIES.items() if spec["role"] == "input"}
    starts = {sid: spec["start"] for sid, spec in inputs.items()}
    later = {"BBG_VIX": "1990-01-02", "BBG_VIX3M": "2007-12-04", "BBG_TIPS10": "2003-01-02", "BBG_RTY": "1987-09-10", "BBG_BKX": "1993-02-22", "BBG_MOVE": "2002-11-12"}
    assert all(pd.Timestamp(starts[sid]) == panel_start for sid in starts if sid not in later)       # ten years before 1997
    assert {sid: starts[sid] for sid in later} == later                                              # where the home series begins: no earlier
    assert all("need_by" in spec for sid, spec in inputs.items() if sid != "BBG_CMT20")                         # the 20-year is a fall-back only


def test_factor_definitions_use_known_series_operations_and_fresh_ids():
    frozen = load_factors("BAA_LT")
    taken, themes = {f["id"] for f in frozen["factors"]}, set(frozen["themes"])
    testable = {sid for sid, spec in SERIES.items() if spec["role"] in ("target", "analytic", "candidate")} | set(FRED)
    ids = []
    for block in BBG["blocks"].values():
        for f in block["factors"]:
            ids.append(f["id"])
            assert set(f["inputs"]) <= testable and f["theme"] in themes | set(block["themes"]) and f["sign"] in (-1, 1) and f["weight"] > 0
            assert f["combine"] in ("single", "spread", "ratio") and all(s["op"] in STEPS for s in f["steps"])
    for f in BBG["display_factors"]:
        ids.append(f["id"])
        assert set(f["inputs"]) <= set(SERIES) and all(s["op"] in STEPS for s in f["steps"])
    assert len(ids) == len(set(ids)) and not set(ids) & taken
    assert not set().union(*(b["themes"] for b in BBG["blocks"].values())) & themes


@pytest.fixture(scope="module")
def made_up_panel():
    """Random walks for every home input and every Bloomberg series: enough rows for a ten-year z-score."""
    rng = np.random.default_rng(7)
    index = pd.bdate_range("2010-01-01", periods=3_200, name="date")
    cols = list(load_series_map()) + list(SERIES) + list(FRED)
    walks = np.exp(np.cumsum(rng.normal(0, 0.01, (len(index), len(cols))), axis=0))
    panel = pd.DataFrame(walks * rng.uniform(1.0, 5.0, len(cols)), index=index, columns=cols)
    panel["DBAA"] += panel[["DGS20", "DGS30"]].max(axis=1)                       # a Baa yield sits above the long Treasury
    return add_derived(panel, load_settings()["derived"])


@pytest.mark.parametrize("name", list(BBG["blocks"]))
def test_each_block_runs_on_the_models_machinery_and_leaves_other_themes_alone(made_up_panel, name):
    settings, cfg, block = load_settings(), load_score_config()["composite"], BBG["blocks"][name]
    frozen = D.run(made_up_panel, settings, cfg)
    res = C.with_factors(made_up_panel, settings, cfg, block["factors"], block["themes"])
    new = [f["id"] for f in block["factors"]]
    assert res["out"]["z"][new].iloc[-1].notna().all()
    touched = {f["theme"] for f in block["factors"]}
    untouched = [t for t in frozen["theme_z"].columns if t not in touched]
    assert res["theme_z"][untouched].equals(frozen["theme_z"][untouched])
    assert not res["composite"].equals(frozen["composite"])
    with pytest.raises(KeyError):
        C.with_factors(made_up_panel.drop(columns=block["factors"][0]["inputs"][0]), settings, cfg, block["factors"], block["themes"])
