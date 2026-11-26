"""The test a candidate block gets, on made-up series: the four conditions, the harness check and the report text."""
import numpy as np
import pandas as pd
import pytest

from ig_oas.backtest import block_test as BT
from ig_oas.config import load_bloomberg_config, load_score_config

CFG, BBG = load_score_config(), load_bloomberg_config()
END = pd.Timestamp("2015-12-31")


@pytest.fixture(scope="module")
def series():
    rng = np.random.default_rng(21)
    index = pd.bdate_range("2003-01-01", "2016-06-30", name="date")
    target = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.012, len(index)))) * 1.2, index=index)       # index OAS in percent
    wave = pd.Series(np.sin(np.arange(len(index)) / 180.0), index=index)
    frozen = wave + pd.Series(rng.normal(0, 0.2, len(index)), index=index).rolling(20).mean().fillna(0)
    return {"target": target, "baa_lt": target + 0.5, "frozen": frozen, "noise": frozen + pd.Series(rng.normal(0, 0.6, len(index)), index=index).rolling(40).mean().fillna(0)}


def test_a_block_equal_to_the_frozen_composite_is_rejected(series):
    r = BT.evaluate(series["frozen"], series["frozen"], series["baa_lt"], series["target"], CFG, BBG["test"], END)
    met = [ok for _, _, ok in r["checks"]]
    assert met[:3] == [False, False, False] and not r["passed"]                      # not above anywhere, and p is 1
    assert r["difference"]["p"] == 1.0 and r["difference"]["share_differ"] == 0.0 and r["phases_above"] == 0 and r["phases"] == 21


def test_a_block_with_foresight_passes_every_condition(series):
    future = series["target"].shift(-126) - series["target"]                         # knows the next six months: above zero means wider
    r = BT.evaluate(series["frozen"], future.fillna(0.0), series["baa_lt"], series["target"], CFG, BBG["test"], END)
    assert r["passed"] and r["difference"]["p"] <= 0.05 and r["phases_above"] == 21


def test_the_harness_figures_and_their_tolerance(series):
    got = BT.harness(series["frozen"], series["baa_lt"], series["target"], CFG, END)
    assert set(got) == {"phase_mean", "first_of_month"} and all(isinstance(v, int) for v in got.values())
    assert BT.harness_ok(got, got, 0.0) and not BT.harness_ok(got, {k: v + 1 for k, v in got.items()}, 0.0)
    assert BT.harness_ok({"phase_mean": 300, "first_of_month": 400}, {"phase_mean": 344, "first_of_month": 436}, 0.20)
    assert not BT.harness_ok({"phase_mean": 250, "first_of_month": 400}, {"phase_mean": 344, "first_of_month": 436}, 0.20)


def test_the_report_section_states_the_verdict_and_holds_no_input_values(series):
    r = BT.evaluate(series["frozen"], series["noise"], series["baa_lt"], series["target"], CFG, BBG["test"], END)
    text = "\n".join(BT.section("## Block b6: Credit cycle", BBG["blocks"]["b6"], r, ["Written by a test.", "REVISED INPUT: FRED_CLAIMS"]))
    assert "## Block b6: Credit cycle" in text and f"Verdict: `{'PASS' if r['passed'] else 'REJECTED'}`" in text
    assert "G1 Bank lending standards (6-month change) (theme G, sign +1, weight 1)" in text and "- REVISED INPUT: FRED_CLAIMS" in text
    rows = [line for line in text.splitlines() if line.startswith(("| 1.", "| 2.", "| 3.", "| 4."))]
    assert len(rows) == 4 and all(line.rstrip(" |").endswith(("yes", "no")) for line in rows)
