import numpy as np
import pandas as pd
import pytest

from ig_oas.backtest import challenger_eval as E
from ig_oas.backtest import evidence, money
from tests.test_evidence import CFG, synthetic


def frame(all_, outside, crisis):
    return pd.DataFrame({"offset": [0, 1], "all": [all_ - 10, all_ + 10], "outside": [outside, outside], "crisis": [crisis, crisis]})


def test_phase_periods_matches_the_evidence_tables():
    comp, baa, target = synthetic()
    end = pd.Timestamp("2019-12-31")
    p = E.phase_periods(comp, baa, target, CFG, None, end)
    ref = evidence.build(comp, baa, target, CFG, None, end)["phases"]
    assert np.allclose(p["all"], ref.loc[ref["rule"] == "composite", "money_py"]) and len(p) == 21
    assert p[["outside", "crisis"]].notna().all().all()
    years, crisis_years = (end - pd.Timestamp("1997-04-01")).days / 365.25, 3.0
    assert np.allclose(p["all"], (p["outside"] * (years - crisis_years) + p["crisis"] * crisis_years) / years, rtol=0.02)


def test_phase_periods_outside_the_crisis_years_has_no_crisis_columns():
    comp, baa, target = synthetic(end="2022-12-30")
    p = E.phase_periods(comp, baa, target, CFG, pd.Timestamp("2020-01-01"), pd.Timestamp("2022-12-30"))
    assert p["all"].notna().all() and p[["outside", "crisis"]].isna().all().all()


def test_verdict_needs_all_three_conditions():
    frozen = frame(300, 150, 2000)
    assert E.verdict(frozen, frame(310, 160, 1500), 0.75)["passed"]             # exactly 75% of the crisis money is enough
    assert not E.verdict(frozen, frame(310, 160, 1499), 0.75)["keeps_crisis"]
    assert not E.verdict(frozen, frame(300, 160, 2000), 0.75)["beats_all"]      # equal is not above
    v = E.verdict(frozen, frame(310, 150, 2000), 0.75)
    assert not v["beats_outside"] and not v["passed"] and v["all"] == 310 and v["frozen_crisis"] == 2000


def test_carried_prefers_the_simpler_challenger_on_a_tie():
    frozen = frame(300, 150, 2000)
    good, better, mixed, bad = (E.verdict(frozen, f, 0.75) for f in
                                (frame(310, 160, 1800), frame(320, 170, 1900), frame(330, 170, 1700), frame(290, 160, 1800)))
    assert E.carried(good, mixed) == "c1"                                       # c2 passes but does not beat c1 on all three
    assert E.carried(good, better) == "c2" and E.carried(bad, good) == "c2"
    assert E.carried(good, bad) == "c1" and E.carried(bad, bad) is None


def test_phases_above_counts_paired_phases_and_refuses_a_mismatch():
    frozen = pd.DataFrame({"offset": [0, 1, 2], "all": [100.0, 200.0, 300.0]})
    other = pd.DataFrame({"offset": [2, 1, 0], "all": [310.0, 200.0, 90.0]})    # paired by offset; equal is not above
    assert E.phases_above(frozen, other) == 1
    with pytest.raises(ValueError):
        E.phases_above(frozen, other[other["offset"] > 0])


END = pd.Timestamp("2019-12-31")


def test_difference_test_gives_nothing_to_a_challenger_that_never_disagrees():
    comp, baa, target = synthetic()
    t = E.difference_test(comp, comp.copy(), baa, target, CFG, None, END)
    assert t["money"] == 0 and t["p"] == 1.0 and t["share_differ"] == 0 and t["shifts"] > 200


def test_difference_test_money_is_the_gap_between_the_two_models():
    comp, baa, target = synthetic()
    other = synthetic(seed=5)[0]
    t = E.difference_test(comp, other, baa, target, CFG, None, END)
    gap = E.phase_periods(other, baa, target, CFG, None, END)["all"].mean() - E.phase_periods(comp, baa, target, CFG, None, END)["all"].mean()
    assert np.isclose(t["money"], gap) and 0 < t["p"] <= 1 and 0 < t["share_differ"] < 1


def test_difference_test_finds_foresight_and_ignores_an_untimed_long_bias():
    comp, baa, target = synthetic()
    ahead = np.sign(target.shift(-63) - target)                                 # above zero when spreads are about to widen
    years = pd.Series(comp.index.year, index=comp.index)
    seer = comp.where(years % 2 == 0, ahead).fillna(comp)                       # foresight in odd years, the frozen composite otherwise
    found = E.difference_test(comp, seer, baa, target, CFG, None, END)
    assert found["money"] > 0 and found["p"] < 0.02
    longer = comp.where(years % 3 != 0, -1.0)                                   # always long every third year: carry, no timing
    assert E.difference_test(comp, longer, baa, target, CFG, None, END)["p"] > 0.10


def test_daily_score_decides_every_day_and_respects_the_hold():
    comp, baa, target = synthetic()
    oas = target.loc[:END]
    free = E.daily_score(comp, baa, oas, CFG, 1)
    assert (free.to_numpy() == np.where(comp.reindex(free.index).to_numpy() > 0, -1, 1)).all()   # a one-day hold is the raw call
    held = E.daily_score(comp, baa, oas, CFG, 63)
    assert held.index.equals(free.index) and len(held) > 5000 and set(held.unique()) == {-1, 1}
    change = np.flatnonzero(np.diff(held.to_numpy()) != 0) + 1
    assert len(change) > 5 and np.diff(change).min() >= 63                      # no score stands less than 63 trading days
    assert (held.to_numpy()[change] == free.to_numpy()[change]).all()           # a change always follows the composite


def test_schedule_test_money_is_the_gap_to_the_phase_mean_and_finds_foresight():
    comp, baa, target = synthetic()
    oas = target.loc[:END]
    phases = E.phase_scores(comp, baa, oas, CFG)
    start = pd.Timestamp("1997-05-01")
    daily = E.daily_score(comp, baa, oas, CFG, 63)
    t = E.schedule_test(daily, phases, oas, CFG, start, END, 252)
    mine = money.pnl(daily, oas, CFG["spread_duration"], CFG["delay"]).loc[start:END].sum() / ((END - start).days / 365.25)
    mean = np.mean([money.pnl(p, oas, CFG["spread_duration"], CFG["delay"]).loc[start:END].sum() for p in phases]) / ((END - start).days / 365.25)
    assert np.isclose(t["money"], mine - mean) and 0 < t["p"] <= 1 and t["shifts"] > 4000 and 0 < t["share_differ"] < 1
    ahead = (target.shift(-63) - target).loc[daily.index]
    seer = pd.Series(np.where(ahead > 0, -1, 1), index=daily.index)             # always on the side spreads are about to take
    found = E.schedule_test(seer, phases, oas, CFG, start, END, 252)
    assert found["money"] > 0 and found["p"] < 0.01


def test_shift_ic_signs_and_one_sided_p():
    rng = np.random.default_rng(4)
    idx = pd.date_range("1930-01-01", periods=600, freq="MS")
    x = pd.Series(rng.normal(0, 1, 600), index=idx)
    y = -x + rng.normal(0, 1, 600)
    hit = E.shift_ic(x, y, -1)
    assert hit["n"] == 600 and hit["ic"] < -0.5 and hit["p"] < 0.01
    assert E.shift_ic(x, y, 1)["p"] > 0.99                                      # the wrong predicted direction earns nothing
    noise = E.shift_ic(x, pd.Series(rng.normal(0, 1, 600), index=idx), -1)
    assert abs(noise["ic"]) < 0.15 and noise["p"] > 0.02


def test_direction_stats_on_a_perfect_and_an_inverted_signal():
    idx = pd.bdate_range("2000-01-03", periods=600)
    rng = np.random.default_rng(3)
    target = pd.Series(100 + np.cumsum(rng.choice([-1.0, 0.0, 1.0], 600)), index=idx)
    fwd = target.shift(-63) - target
    dates = idx[::21]
    perfect = E.direction_stats(fwd, target, 63, dates)
    assert perfect["hit"] == 1.0 and perfect["ic"] > 0.99 and E.direction_stats(-fwd, target, 63, dates)["hit"] == 0.0
    assert perfect["n"] == int((fwd.reindex(dates).dropna() != 0).sum()) and 0 < perfect["base_wider"] < 1
