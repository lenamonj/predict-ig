"""Candidate factors on made-up data: the calendar step, the blocks and section 9 of the notebook.
No terminal, no network, no snapshot."""
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from ig_oas import candidates, report
from ig_oas.config import load_bloomberg_config, load_score_config, load_series_map, load_settings
from ig_oas.data import bbg_store
from ig_oas.data.panel import add_derived
from ig_oas.models import direction as D

BBG = load_bloomberg_config()
T = pd.Timestamp


def test_bbg_panel_respects_the_lag_and_the_carry_limit(tmp_path):
    cal = pd.bdate_range("2026-11-02", "2026-11-30", name="date")
    obs = pd.DataFrame({"date": pd.to_datetime(["2026-11-03", "2026-11-04"]), "value": [1.0, 2.0]})
    for sid in ("DAILY", "SLOW", "LAGGED"):
        bbg_store.append(tmp_path, sid, obs, T("2026-11-04 18:00"))
    series = {"DAILY": {}, "SLOW": {"ffill_limit_days": 45}, "LAGGED": {"lag_days": 2}, "NOT_PULLED": {}}
    panel = candidates.bbg_panel(cal, series, tmp_path)
    assert list(panel.columns) == ["DAILY", "SLOW", "LAGGED"]                        # a series with no file is left out
    assert np.isnan(panel.at[T("2026-11-02"), "DAILY"]) and panel.at[T("2026-11-04"), "DAILY"] == 2.0
    assert panel.at[T("2026-11-13"), "DAILY"] == 2.0 and np.isnan(panel.at[T("2026-11-16"), "DAILY"])   # carried 10 days, not 12
    assert panel.at[T("2026-11-30"), "SLOW"] == 2.0
    assert panel.at[T("2026-11-05"), "LAGGED"] == 1.0 and panel.at[T("2026-11-06"), "LAGGED"] == 2.0     # known two days late
    early = pd.DataFrame({"date": pd.date_range("2024-01-31", "2025-11-30", freq="ME").append(pd.bdate_range("2026-01-02", "2026-11-04")), "value": 3.0})
    bbg_store.append(tmp_path, "MONTHLY_FIRST", early, T("2026-11-04 18:00"))
    long = pd.bdate_range("2024-01-02", "2026-11-30", name="date")
    wide = candidates.bbg_panel(long, {"MONTHLY_FIRST": {}}, tmp_path)["MONTHLY_FIRST"]
    assert wide.first_valid_index() == T("2026-01-02")                               # the month-end years are not used


def test_fred_panel_uses_each_series_only_after_its_publication_lag(tmp_path):
    class Client:
        def get_series(self, sid):
            return pd.Series([10.0, 20.0], index=pd.to_datetime(["2026-07-01", "2026-10-01"]))

    cal = pd.bdate_range("2026-08-03", "2026-11-25", name="date")
    spec = {"Q": {"series": "ANY", "lag_days": 50, "ffill_limit_days": 150}}
    panel = candidates.fred_panel(cal, spec, Client(), tmp_path, 12)
    assert np.isnan(panel.at[T("2026-08-19"), "Q"]) and panel.at[T("2026-08-20"), "Q"] == 10.0          # 2026-07-01 plus 50 days
    assert panel.at[T("2026-11-19"), "Q"] == 10.0 and panel.at[T("2026-11-20"), "Q"] == 20.0


@pytest.fixture(scope="module")
def made_up():
    """The model and every candidate series as random walks, with block b3's Bloomberg inputs absent."""
    rng = np.random.default_rng(11)
    index = pd.bdate_range("2012-01-02", periods=3_300, name="date")
    absent = {"BBG_MBS_OAS", "BBG_EUR_IG_OAS"}
    cols = list(load_series_map()) + [s for s in list(BBG["series"]) + list(BBG["fred_series"]) if s not in absent]
    walks = np.exp(np.cumsum(rng.normal(0, 0.01, (len(index), len(cols))), axis=0))
    panel = pd.DataFrame(walks * rng.uniform(1.0, 5.0, len(cols)), index=index, columns=cols)
    panel["DBAA"] += panel[["DGS20", "DGS30"]].max(axis=1)
    panel = add_derived(panel, load_settings()["derived"])
    settings, cfg = load_settings(), load_score_config()
    res = D.run(panel, settings, cfg["composite"])
    cand = {"config": BBG, "panel": panel, "fred_error": None, **candidates.run(panel, settings, cfg["composite"], BBG)}
    comp = res["composite"].dropna()
    view = SimpleNamespace(panel=panel, settings=settings, cfg=cfg, res=res, comp=comp, asof=comp.index[-1])
    return view, cand


def test_run_builds_complete_blocks_and_names_what_the_others_lack(made_up):
    view, cand = made_up
    assert set(cand["blocks"]) == {"b1", "b2", "b4", "b5", "b6"} and cand["skipped"] == {"b3": ["BBG_EUR_IG_OAS", "BBG_MBS_OAS"]}
    z = cand["factors"]["z"]
    assert "C12" in z and "C10" not in z and "C11" not in z                         # a factor is built when its own inputs are there
    assert {f["id"] for f in BBG["display_factors"]} <= set(z.columns) and z.iloc[-1].notna().all()
    assert candidates.missing(BBG["blocks"]["b3"]["factors"], view.panel.assign(BBG_MBS_OAS=np.nan)) == ["BBG_EUR_IG_OAS", "BBG_MBS_OAS"]
    for res in cand["blocks"].values():
        assert not res["composite"].equals(view.res["composite"])


def test_section_nine_draws_what_there_is_and_says_what_is_missing(made_up, monkeypatch, tmp_path):
    view, cand = made_up
    monkeypatch.setattr(report, "_cand", lambda v: cand)
    table = report.candidate_status_table(view)
    assert "BBG_VIX" not in table.index and table.at["FRED_SLOOS", "source"] == "FRED" and table.at["BBG_MBS_OAS", "first"] == ""
    assert table.at["BBG_IG_OASD", "field"] == "to be found" and table.at["BBG_IG_OAS", "used by"] == "A10, A11, C10, C11, X2"
    note = report.candidate_blocks_note(view)
    assert "**b6 Credit cycle**: complete" in note and "**b3 Cross-market relative value**: not complete, lacks BBG_EUR_IG_OAS, BBG_MBS_OAS." in note

    full = report.fig_candidate_breakdown(view, "b2")
    assert len(full.data[0].x) == 5 and full.data[1].marker.symbol == "diamond" and "no vote" in full.layout.title.text
    assert "Composite with this block:" in full.layout.annotations[0].text and "No vote." in full.layout.annotations[0].text
    partial = report.fig_candidate_breakdown(view, "b3")
    assert list(partial.data[0].y) == ["C12 Financials less industrials OAS impulse"] and "no data for C10, C11" in partial.layout.annotations[0].text
    assert len(report.fig_display_factors(view).data[0].x) == len(BBG["display_factors"])

    card = report.candidate_scorecard(view)
    assert list(card["block"].unique()) == ["b1", "b2", "b3", "b4", "b5", "b6", "display"] and len(card) == 17 - 2 + 24
    assert card.loc[card["block"] == "b2", "pressure"].abs().is_monotonic_decreasing
    assert "Pressure on spreads" in report.style_candidates(card).to_html()
    lines = report.fig_candidate_composite(view)
    assert len(lines.data) == 1 + 5 and lines.data[0].name == "model (frozen composite)"
    assert report.candidate_calls_note(view).count("No vote.") == 5
    assert list(tmp_path.iterdir()) == []


def test_section_nine_on_a_machine_with_no_candidate_data(made_up, monkeypatch):
    view, _ = made_up
    bare = view.panel[[c for c in view.panel if not c.startswith(("BBG_", "FRED_"))]]
    empty = {"config": BBG, "panel": bare, "fred_error": "FRED_API_KEY is not set in .env",
             **candidates.run(bare, view.settings, view.cfg["composite"], BBG)}
    monkeypatch.setattr(report, "_cand", lambda v: empty)
    assert empty["blocks"] == {} and len(empty["skipped"]) == 6
    for fig in (report.fig_candidate_breakdown(view, "b1"), report.fig_display_factors(view), report.fig_candidate_composite(view)):
        assert len(fig.data) == 0 and "No data for this on this machine" in fig.layout.annotations[0].text
    assert report.candidate_scorecard(view).empty and "nothing to compare" in report.candidate_calls_note(view)
    assert "FRED candidates were not loaded" in report.candidate_blocks_note(view)


def test_usage_table_reads_the_log_and_the_budget(monkeypatch, tmp_path):
    monkeypatch.setattr(report, "ROOT", tmp_path)
    assert report.bbg_usage_table()["values charged"].tolist() == [0, 0]
    bbg_store.charge(tmp_path / BBG["usage_log"], {"when": pd.Timestamp.now() - pd.Timedelta(hours=30), "mode": "backfill", "series": "S", "ticker": "T",
                                                  "field": "PX_LAST", "start": "1996-12-31", "end": "2012-04-30", "planned": 4000, "rows": 3900})
    table = report.bbg_usage_table()
    assert table["values charged"].tolist() == [0, 4000] and table["budget, values"].iloc[0] == BBG["budget"]["max_points_per_window"]
