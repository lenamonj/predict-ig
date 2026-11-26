"""The notebook's report module on a small made-up model: no network, no snapshot, no stored target."""
from dataclasses import replace

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest

from ig_oas import reading, report
from ig_oas.backtest import money
from ig_oas.scoring.scorecard import composite, compute_factors, theme_scores

Z = {"window": 250, "min_periods": 60, "clip": 3.0}
LIB = {"themes": {"A": {"name": "Valuation", "weight": 1.0}, "B": {"name": "Volatility", "weight": 1.0}},
       "factors": [{"id": "A1", "theme": "A", "name": "Spread level", "inputs": ["X", "Y"], "combine": "spread", "steps": [{"op": "level"}], "sign": -1, "weight": 3},
                   {"id": "B1", "theme": "B", "name": "VIX level", "inputs": ["V"], "combine": "single", "steps": [{"op": "level"}], "sign": -1, "weight": 1},
                   {"id": "B2", "theme": "B", "name": "VIX impulse", "inputs": ["V"], "combine": "single", "steps": [{"op": "diff", "n": 21}], "sign": 1, "weight": 2},
                   {"id": "B9", "theme": "B", "name": "Switched off", "inputs": ["V"], "combine": "single", "steps": [{"op": "level"}], "sign": 1, "weight": 0}]}
CFG = {"hold": 3, "delay": 1, "spread_duration": 7.0, "trend_window": 63, "phase_step": 21, "incomplete_after_days": 3,
       "dev_end": "2021-12-31", "second_look_start": "2022-01-01", "freeze_date": "2026-05-01", "tripwire_call_loss_bp": -233}
SETTINGS = {"zscore": Z, "derived": {}}
SERIES_MAP = {k: {"source": "fred", "lag_days": 0} for k in "XYV"}
START = pd.Timestamp("2018-01-02")


@pytest.fixture(scope="module")
def view() -> report.View:
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2012-01-02", periods=3800)
    panel = pd.DataFrame({k: np.cumsum(rng.normal(0, 1, len(idx))) + 50 for k in "XYV"}, index=idx)
    out = compute_factors(LIB["factors"], panel, Z)
    raw, tz = theme_scores(out["pressure"], LIB["factors"], LIB["themes"], Z)
    res = {"library": LIB, "out": out, "theme_raw": raw, "theme_z": tz, "composite": composite(tz, LIB["themes"])}
    target = pd.Series(np.exp(np.cumsum(rng.normal(0, 0.01, len(idx)))) * 1.2, index=idx)       # index OAS in percent
    status = pd.DataFrame({"series": list("XYV"), "last_obs": [idx[-1].date()] * 3})
    r = reading.build(res["composite"], tz, status, target, list("XYV"), CFG, SERIES_MAP, idx[-1], pd.DataFrame({"date": pd.to_datetime([])}),
                      pd.Series(dtype=int), shadow={"hold_days": 63, "shadow_since": "2026-06-01"})
    return report.View(CFG, SETTINGS, SERIES_MAP, panel, status, res, target, list("XYV"), r, pd.Timestamp("2026-07-27 08:00"), start=START)


def test_the_view_reads_the_reading_and_starts_the_history_where_the_evidence_does(view):
    assert view.asof == view.panel.index[-1] and view.model.equals(view.r["model"]) and view.first == START and view.has_development
    assert view.comp.index[-1] == view.asof and view.bp.iloc[-1] == pytest.approx(view.target.iloc[-1] * 100)
    short = replace(view, target=view.target.where(view.target.index >= "2024-01-01"))                 # a machine with three years of the index
    assert short.first == pd.Timestamp("2024-01-01") and not short.has_development


def test_next_change_says_what_the_next_decision_can_do(view):
    r = {**view.r, "model_score": -1, "raw_call": -1, "composite": 0.93, "change_allowed_next": True, "next_decision": pd.Timestamp("2026-08-03")}
    assert report.next_change(replace(view, r=r)) == "next decision 2026-08-03: a change to +1 needs the composite at or below zero, a move of -0.93"
    held = report.next_change(replace(view, r={**r, "change_allowed_next": False}))
    assert held == "next decision 2026-08-03: no change is allowed yet (a score stands for at least 3 decision dates)"
    turned = report.next_change(replace(view, r={**r, "raw_call": 1, "composite": -0.2}))
    assert turned == "next decision 2026-08-03: the raw call is already +1, so the score changes if the composite is still at or below zero"


def test_header_shows_the_score_the_record_and_any_tripwire(view):
    text = report.header_html(view)
    assert report.SCORE_TEXT[view.r["model_score"]] in text and "nothing recorded" in text and "Shadow schedule (no vote)" in text
    assert f"reading for {view.asof:%Y-%m-%d}" in text and "3 of 3 inputs in" in text and "Tripwires firing" not in text
    fired = report.header_html(replace(view, r={**view.r, "tripwires": ["call loss"], "notes": {"V": "served from <cache>"}}))
    assert "Tripwires firing" in fired and "call loss" in fired and "served from &lt;cache&gt;" in fired


def test_theme_and_factor_terms_rebuild_the_composite_exactly(view):
    for date in (view.asof, view.comp.index[-64]):
        comp = view.res["composite"].at[date]
        assert report.theme_terms(view, date).sum() == pytest.approx(comp, abs=1e-12)
        terms, k = report.factor_terms(view, date)
        assert list(terms.index) == ["A1", "B1", "B2"] and terms.sum() + k == pytest.approx(comp, abs=1e-12)
        pressure = view.res["out"]["pressure"].loc[date, terms.index]
        assert (np.sign(terms) == np.sign(pressure)).all()                       # a factor's term has the sign of its pressure
    # with no theme at its cap the constant is exactly what the themes' trailing means take off
    t = view.res["theme_raw"].loc[:view.asof].tail(Z["window"])
    assert (view.res["theme_z"].loc[view.asof].abs() < Z["clip"]).all()
    assert report.factor_terms(view, view.asof)[1] == pytest.approx(-(t.mean() / t.std()).mean(), abs=1e-12)


def test_breakdown_charts_are_sorted_coloured_by_direction_and_carry_the_diamond(view):
    for fig, n in ((report.fig_theme_breakdown(view), 2), (report.fig_factor_breakdown(view), 3)):
        bars, diamonds, wider, tighter = fig.data
        assert (wider.name, tighter.name) == ("today: toward wider", "today: toward tighter") and bars.showlegend is False
        assert (wider.marker.color, tighter.marker.color) == (report.SCORE_COLOR[-1], report.SCORE_COLOR[1])
        assert isinstance(bars, go.Bar) and len(bars.x) == n and list(bars.x) == sorted(bars.x)
        assert list(bars.marker.color) == [report.SCORE_COLOR[-1] if x > 0 else report.SCORE_COLOR[1] for x in bars.x]
        assert diamonds.marker.symbol == "diamond" and list(diamonds.y) == list(bars.y) and f"{view.comp.index[-64]:%Y-%m-%d}" in diamonds.name
        assert f"as of {view.asof:%Y-%m-%d}" in fig.layout.title.text
    assert "which is the composite" in report.fig_theme_breakdown(view).layout.annotations[0].text


def test_the_index_chart_shades_every_score_period_and_the_shares_add_up(view):
    fig = report.fig_oas_signal(view)
    m = view.model.loc[view.first:]
    assert len(fig.layout.shapes) == int(m.ne(m.shift()).sum())
    assert {s.fillcolor for s in fig.layout.shapes} <= {report.SCORE_COLOR[1], report.SCORE_COLOR[-1]}
    shares = [int(t.name.split(", ")[-1].split("%")[0]) for t in fig.data[1:]]
    assert 99 <= sum(shares) <= 101 and list(fig.data[0].y) == list(view.bp.loc[view.first:])


def test_outcomes_are_six_month_changes_that_end_inside_the_development_sample(view):
    pairs, bp = report.outcome_pairs(view), view.bp
    last = pairs.index[-1]
    assert pairs.index[0] >= view.first and bp.index[bp.index.get_loc(last) + report.HORIZON] <= pd.Timestamp(CFG["dev_end"])
    assert bp.index[bp.index.get_loc(last) + report.HORIZON + 1] > pd.Timestamp(CFG["dev_end"])
    i = bp.index.get_loc(pairs.index[10])
    assert pairs["dy"].iloc[10] == pytest.approx(bp.iloc[i + report.HORIZON] - bp.iloc[i]) and pairs["c"].iloc[10] == view.comp.at[pairs.index[10]]
    table, today, rows = report.outcome_buckets(pairs, 0.3)
    assert table["n"].sum() == len(pairs) and (table["p25"] <= table["p50"]).all() and (table["p50"] <= table["p75"]).all()
    assert table.at[today, "label"] == "+0.25<br>to +0.50" and rows.loc[rows["bucket"] == today, "c"].between(0.25, 0.5).all()


def test_money_sources_split_the_yardstick_into_spread_move_and_carry(view):
    t = report.money_sources_table(view)
    assert list(t.index) == [report.MODEL, report.ALWAYS, report.TREND]
    years = (view.asof - view.first).days / 365.25
    for label, sc in report.rules(view).items():
        total = money.pnl(sc, view.oas, 7.0, 1).loc[view.first:].sum() / years
        assert t.at[label, "calling the spread move"] + t.at[label, "carry"] == pytest.approx(total, abs=1.5)     # each part is rounded to 1bp
        assert t.at[label, "total"] == pytest.approx(total, abs=0.5)
    assert t.at[report.ALWAYS, "carry"] > 0                                      # a permanent overweight always earns the spread


def test_performance_table_matches_the_yardstick_and_gives_no_rate_under_a_year(view):
    t = report.performance_table(view).data
    dev, fwd = "development, 2018-01 to 2021-12", "forward record, from 2026-05-01"
    assert [w for w in t.index.get_level_values("window").unique()] == [dev, "second look, 2022-01 to 2026-11-06", fwd]
    a, b = START, pd.Timestamp(CFG["dev_end"])
    sc = report._evidence_path(view, view.model).loc[:b]
    s = money.summary(money.pnl(sc, view.oas.loc[:b], 7.0, 1), a, b)
    row = t.loc[(dev, report.MODEL)]
    assert row["money a year, bp"] == pytest.approx(s["money_py"]) and row["worst drawdown, bp"] == pytest.approx(s["max_dd"])
    assert row["calls"] == len(money.calls(sc, view.oas.loc[:b], 7.0, 1, a, b))
    assert t.loc[(dev, report.ALWAYS), "calls"] == 1 and t.loc[(dev, report.ALWAYS), "changes a year"] == 0
    assert np.isnan(t.loc[(fwd, report.MODEL), "money a year, bp"]) and np.isfinite(t.loc[(fwd, report.MODEL), "money in total, bp"])
    assert "under a year" in report.performance_table(view).to_html()


def test_the_displaced_path_and_the_phases_are_the_evidence_calculations(view):
    a, b = START, pd.Timestamp(CFG["dev_end"])
    actual, shifted = report.displaced_money(view)
    ref = money.displaced(report._evidence_path(view, view.model).loc[:b], view.oas.loc[:b], 7.0, 1, a, b)
    assert len(shifted) == ref["n"] and shifted.mean() == pytest.approx(ref["mean_py"]) and (shifted >= actual).mean() == pytest.approx(ref["share_at_or_above"])
    phases = report.phase_money(view)
    assert len(phases) == CFG["phase_step"] and phases.notna().all()
    fig = report.fig_credibility(view)
    assert len(fig.data) == 2 and f"{actual:,.0f}bp a year" in fig.layout.annotations[0].text and fig.layout.annotations[1].text.startswith("21 decision days: mean ")


def test_scorecard_groups_by_theme_and_each_subtotal_is_the_sum_of_its_rows(view):
    t = report.scorecard_table(view)
    assert list(t.index) == ["A1", "A", "B2", "B1", "B"] or list(t.index) == ["A1", "A", "B1", "B2", "B"]
    assert list(t.columns) == list(report.SCORECARD_HEADERS)
    assert t.at["A", "factor"] == "A theme: Valuation" and t.at["B", "push"] == pytest.approx(t.loc[["B1", "B2"], "push"].sum())
    assert t.at["A", "push"] == pytest.approx(view.res["theme_raw"].at[view.asof, "A"]) and abs(t["push"].iloc[2]) >= abs(t["push"].iloc[3])
    z = view.res["out"]["z"]["B1"]
    assert t.at["B1", "z_chg_1m"] == pytest.approx(z.iloc[-1] - z.iloc[-22]) and t.at["B1", "observed"] == pd.Timestamp(view.asof.date())
    assert t.at["A1", "source"] == "fred" and t.at["A1", "sign"] == "-" and t.at["A1", "recipe"] == "X less Y; level"
    html = report.style_scorecard(t).to_html()
    assert "Pressure on spreads (red = wider)" in html and "font-weight: 700" in html and "rgba(" in html
    assert list(report.theme_numbers(view).columns) == list(report.THEME_HEADERS.values())


def test_the_rule_tables_follow_the_model(view):
    d = report.decision_table(view, months=12)
    assert len(d) == 12 and d["score"].equals(view.model.tail(12)) and set(d["raw call"]) <= {-1, 1}
    assert (d.loc[~d["held back"], "raw call"] == d.loc[~d["held back"], "score"]).all()
    calls = report.calls_table(view, last=5)
    assert len(calls) == 5 and pd.isna(calls["end"].iloc[-1]) and calls["score"].iloc[-1] == view.r["model_score"]
    assert report.calls_summary(view).startswith(f"{len(money.calls(view.model, view.oas, 7.0, 1, start=view.first))} calls since 2018-01-02")
    x = report.crosscheck_table(view)
    assert len(x) == 12 and set(x["reads"]) <= {"silent", "agrees", "disagrees"} and x["model score"].iloc[-1] == view.r["model_score"]
    fw = report.forward_record(view)
    assert list(fw.index) == ["model", "as submitted", "shadow schedule (no vote)"] and fw.at["as submitted", "money, bp"] == 0
    assert fw.at["model", "money, bp"] == round(view.r["forward"]["model_only"])


def test_every_chart_draws_and_carries_its_as_of_date(view):
    figs = [report.fig_oas_signal(view), report.fig_theme_heatmap(view), report.fig_composite(view), report.fig_band_position(view),
            report.fig_conditional_outcomes(view), report.fig_entry_paths(view), report.fig_money(view), report.fig_money_by_year(view),
            report.fig_credibility(view), report.fig_zscore(view, "B1")]
    assert all(len(f.data) >= 2 and f"as of {view.asof:%Y-%m-%d}" in f.layout.title.text for f in figs)
    assert report.fig_composite(view).data[1].yaxis == "y2" and report.fig_composite(view).layout.yaxis2.side == "right"
    band = report.fig_band_position(view)
    assert band.data[0].marker.color == report.SCORE_COLOR[view.r["model_score"]] and band.data[1].marker.symbol == "diamond"
    assert band.data[0].x[0] == pytest.approx(view.comp.iloc[-1]) and band.data[1].x[0] == pytest.approx(view.comp.iloc[-64])
    assert report.zscore_note(view, "B1").startswith("pressure = z times sign = ") and "composite rebuilt from the tables" in report.rebuild_note(view)
    assert list(report.input_table(view).index) == list("XYV") and len(report.factor_definitions(view).data) == 3


def test_a_machine_with_a_short_index_history_says_so_instead_of_scoring_the_development_sample(view):
    short = replace(view, target=view.target.where(view.target.index >= "2024-01-01"))
    for fig in (report.fig_conditional_outcomes(short), report.fig_credibility(short)):
        assert len(fig.data) == 0 and "begins on 2024-01-01" in fig.layout.annotations[0].text
    windows = report.performance_table(short).data.index.get_level_values("window").unique()
    assert list(windows) == ["forward record, from 2026-05-01"]
    assert len(report.fig_money(short).data) == 4 and len(report.fig_oas_signal(short).data) == 3 and len(report.fig_entry_paths(short).data) >= 2


def test_the_neutral_zone_study_puts_the_current_rule_first_and_needs_the_development_sample(view):
    table = report.band_study(view)
    assert table.index[0] == "frozen rule" and len(table) == 5 and table["neutral"].iloc[0] < 0.01 and table["neutral"].is_monotonic_increasing
    data = report.band_study_table(view).data
    assert data.index[0] == report.CURRENT_RULE and np.isnan(data["enter"].iloc[0]) and data["leave"].iloc[1] == data["enter"].iloc[1] / 2
    assert set(data["today"]) <= set(report.SCORE_TEXT.values()) and data["today"].iloc[0] == report.SCORE_TEXT[view.r["model_score"]]
    fig = report.fig_band_study(view)
    assert fig.data[0].type == "bar" and len(fig.data[0].x) == 5 and fig.data[1].name == "return to risk (rhs)"
    assert "no neutral zone is adopted" in report.band_verdict_note(view) and "sitting out gave up" in report.band_verdict_note(view)
    short = replace(view, target=view.target.where(view.target.index >= "2024-01-01"))
    assert list(report.band_study_table(short).columns) == ["note"] and len(report.fig_band_study(short).data) == 0
    assert "no neutral zone is adopted" in report.band_verdict_note(short) and "Needs the index" in report.band_verdict_note(short)


def test_the_call_chart_puts_the_index_above_the_composite_and_shades_every_score_period(view):
    fig = report.fig_call_vs_index(view)
    index, comp = fig.data
    assert (index.name, comp.name) == ("index OAS, bp", "composite") and (index.yaxis, comp.yaxis) == ("y", "y2")
    assert np.allclose(np.asarray(index.y, dtype=float), view.bp.loc[view.first:].to_numpy())
    assert np.allclose(np.asarray(comp.y, dtype=float), view.comp.loc[view.first:].to_numpy())
    assert fig.layout.yaxis.type == "log" and index.line.width > comp.line.width             # the index is the heavier line
    periods = report.explain.score_periods(view.model.loc[view.first:], view.asof)
    shaded = [sh for sh in fig.layout.shapes if sh.type == "rect"]
    assert len(shaded) == 2 * len(periods) and f"as of" not in fig.layout.title.text and f"{view.asof:%Y-%m-%d}" in fig.layout.title.text
