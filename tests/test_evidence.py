import numpy as np
import pandas as pd

from ig_oas.backtest import evidence

CFG = {"spread_duration": 7.0, "hold": 3, "delay": 1, "trend_window": 63, "phase_step": 21}


def synthetic(seed=1, end="2019-12-31"):
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("1986-01-02", end)
    baa = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.01, len(idx)))), index=idx)
    target = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.01, len(idx)))), index=idx).where(idx >= "1996-12-31")
    comp = pd.Series(rng.normal(0, 1, len(idx)), index=idx).rolling(60).mean()
    return comp, baa, target


def test_build_runs_end_to_end_and_has_the_agreed_shape():
    comp, baa, target = synthetic()
    t = evidence.build(comp, baa, target, CFG, None, pd.Timestamp("2019-12-31"))
    assert list(t["headline"].index) == evidence.RULES and len(t["phases"]) == 21 * 5
    assert {"money_py", "money_py_d0", "money_py_d5", "ratio", "max_dd", "displaced_share"} <= set(t["headline"].columns)
    assert list(t["subperiods"].columns) == ["1997-2006", "2007-2009", "2010-2019", "outside 2007-2009"]
    assert t["headline"].loc["always +1", "changes_py"] == 0 and t["calls"]["score"].isin([-1, 1]).all()
    assert t["calls"]["start"].min() >= pd.Timestamp("1997-04-01") and t["phase_calls"]["offset"].nunique() == 21


def test_money_is_counted_from_count_from_but_paths_do_not_restart():
    comp, baa, target = synthetic(end="2022-12-30")
    full = evidence.build(comp, baa, target, CFG, None, pd.Timestamp("2022-12-30"))["calls"]
    late = evidence.build(comp, baa, target, CFG, pd.Timestamp("2020-01-01"), pd.Timestamp("2022-12-30"))
    assert late["calls"]["start"].min() <= pd.Timestamp("2020-01-01")           # the call standing at the boundary is kept
    same = late["calls"].merge(full, on=["start", "score"], suffixes=("", "_full"))
    assert len(same) == len(late["calls"])                                      # same path: no restart, no new clock
    assert late["calls"]["money"].abs().sum() < full["money"].abs().sum()       # only money from 2020 on is counted
    assert list(late["subperiods"].columns) == ["2020 on"]


def test_reproduction_passes_inside_ten_percent_and_names_a_miss():
    phases = pd.DataFrame({"rule": "composite", "offset": range(21), "money_py_d0": 350.0, "ratio_d0": 0.70, "max_dd_d0": -1000.0})
    exp = {"money_py": 366, "ratio": 0.73, "mean_worst_drawdown": -1017, "tolerance": 0.10}
    ok, lines = evidence.reproduction(phases, exp)
    assert ok and len(lines) == 3
    ok, lines = evidence.reproduction(phases.assign(money_py_d0=300.0), exp)
    assert not ok and "money" in lines[0] and "-18" in lines[0]


def test_call_loss_p5_and_render():
    calls = pd.DataFrame({"money": np.arange(-50.0, 50.0), "offset": 0})
    assert evidence.call_loss_p5(calls) == np.percentile(calls["money"], 5)
    comp, baa, target = synthetic()
    text = evidence.render(evidence.build(comp, baa, target, CFG, None, pd.Timestamp("2019-12-31")), "## Development sample (1997-05 to 2019-12)", ["note one"])
    assert text.startswith("## Development sample (1997-05 to 2019-12)") and "always +1" in text and "note one" in text


def test_committed_calls_reads_back_what_render_wrote():
    """A report holds one calls table per section; the score by start date must come back exactly, across sections."""
    comp, baa, target = synthetic(end="2022-12-30")
    dev = evidence.build(comp, baa, target, CFG, None, pd.Timestamp("2019-12-31"))
    look = evidence.build(comp, baa, target, CFG, pd.Timestamp("2020-01-01"), pd.Timestamp("2022-12-30"))
    report = "\n".join(["# Report", "", evidence.render(dev, "## Development", ["note"]), evidence.render(look, "## Second look", ["note"])])
    got = evidence.committed_calls(report)
    want = pd.concat([dev["calls"], look["calls"]]).drop_duplicates("start").set_index("start")["score"].sort_index()
    assert got.index.equals(pd.DatetimeIndex(want.index)) and (got.to_numpy() == want.to_numpy()).all()
    assert len(got) > 20 and (np.diff(got.to_numpy()) != 0).all()               # a new call always changes the score


def test_the_committed_report_holds_calls_from_1997_that_alternate():
    from ig_oas.config import ROOT, load_score_config
    got = evidence.committed_calls((ROOT / load_score_config()["paths"]["report"]).read_text(encoding="utf-8"))
    assert got.index[0] == pd.Timestamp("1997-05-01") and got.iloc[0] == -1 and (np.diff(got.to_numpy()) != 0).all()


def test_second_look_verdict():
    phases = pd.DataFrame({"rule": "composite", "offset": range(21), "money_py": [10.0] * 21})
    assert evidence.second_look_verdict(phases) == (True, 10.0)
    assert evidence.second_look_verdict(phases.assign(money_py=-0.5)) == (False, -0.5)
