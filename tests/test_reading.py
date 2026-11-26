import pandas as pd
import pytest

from ig_oas import reading
from ig_oas.config import load_score_config, load_settings

CAL = pd.bdate_range("2026-10-26", "2026-11-13")
SMAP = {"DGS10": {"lag_days": 0}, "EFFR": {"lag_days": 1}, "^GSPC": {"lag_days": 0}}
INPUTS = ["DGS10", "EFFR", "^GSPC"]


def status(dgs10, effr, gspc):
    return pd.DataFrame({"series": INPUTS, "last_obs": [pd.Timestamp(d).date() if d else None for d in (dgs10, effr, gspc)]})


def test_model_inputs_are_the_seventeen_series():
    assert reading.model_inputs(load_score_config(), load_settings()) == sorted(
        ["DAAA", "DBAA", "DFF", "DFII10", "DGS10", "DGS2", "DGS20", "DGS30", "EFFR", "T10Y2Y", "T10YIE", "VIXCLS", "VXVCLS",
         "^BKX", "^GSPC", "^MOVE", "^RUT"])


def test_completeness_respects_each_series_lag():
    c = reading.completeness(status("2026-11-05", "2026-11-05", "2026-11-06"), INPUTS, SMAP, pd.Timestamp("2026-11-06"), CAL)
    assert c.set_index("series")["complete"].to_dict() == {"DGS10": False, "EFFR": True, "^GSPC": True}
    assert reading.latest_complete(status("2026-11-05", "2026-11-05", "2026-11-06"), INPUTS, SMAP, CAL) == pd.Timestamp("2026-11-05")


def test_a_series_that_has_moved_past_the_date_counts_as_complete_and_a_missing_one_does_not():
    c = reading.completeness(status("2026-11-06", "2026-11-06", None), INPUTS, SMAP, pd.Timestamp("2026-11-04"), CAL)
    assert c.set_index("series")["complete"].to_dict() == {"DGS10": True, "EFFR": True, "^GSPC": False}


def test_a_series_with_no_observation_at_all_stops_the_reading_and_is_named():
    with pytest.raises(ValueError, match=r"\^GSPC"):
        reading.latest_complete(status("2026-11-06", "2026-11-06", None), INPUTS, SMAP, CAL)


def test_decision_reading_is_pending_then_expires_after_three_trading_days():
    d = pd.Timestamp("2026-11-02")
    st = status("2026-10-30", "2026-11-05", "2026-11-05")                       # DGS10 never arrives for the decision date
    assert reading.decision_status(d, pd.Timestamp("2026-11-04"), CAL, st, INPUTS, SMAP, 3) == ("pending", "DGS10")
    assert reading.decision_status(d, pd.Timestamp("2026-11-05"), CAL, st, INPUTS, SMAP, 3) == ("expired", "DGS10")
    assert reading.decision_status(d, pd.Timestamp("2026-11-05"), CAL, status("2026-11-02", "2026-11-05", "2026-11-05"), INPUTS, SMAP, 3) == ("complete", None)


def test_history_has_one_row_per_asof_and_is_never_rewritten(tmp_path):
    f = tmp_path / "history.parquet"
    assert reading.record(f, {"asof": pd.Timestamp("2026-11-05"), "composite": 0.5, "model_score": -1})
    assert not reading.record(f, {"asof": pd.Timestamp("2026-11-05"), "composite": 9.9, "model_score": 1})
    assert reading.record(f, {"asof": pd.Timestamp("2026-11-06"), "composite": 0.4, "model_score": -1})
    h = pd.read_parquet(f)
    assert h["asof"].tolist() == list(pd.to_datetime(["2026-11-05", "2026-11-06"])) and h["composite"].tolist() == [0.5, 0.4]


def test_missed_days_are_caught_up_in_order_without_touching_old_rows(tmp_path):
    f = tmp_path / "history.parquet"
    reading.record(f, {"asof": pd.Timestamp("2026-11-03"), "composite": 0.5, "raw_call": -1, "model_score": -1})
    idx = pd.bdate_range("2026-11-02", "2026-11-06")
    comp = pd.Series([0.9, 0.8, 0.7, 0.6, 0.5], index=idx)
    model = pd.Series([-1], index=[idx[0]])
    rows = reading.history_rows(comp, model, idx[1:][::-1])                     # handed over newest first
    assert reading.record_all(f, rows) == 3
    h = pd.read_parquet(f)
    assert h["asof"].tolist() == list(idx[1:]) and h["composite"].tolist() == [0.5, 0.7, 0.6, 0.5] and h["model_score"].eq(-1).all()


def test_build_uses_the_latest_complete_date_and_honours_the_gate_log():
    idx = pd.bdate_range("2026-01-01", "2026-11-13")
    comp = pd.Series(1.0, index=idx)
    comp.loc["2026-06-01":] = -1.0                                             # the raw call turns to +1 on 2026-06-01
    theme_z = pd.DataFrame({"A": 0.5}, index=idx)
    target = pd.Series(1.0, index=pd.bdate_range("2015-01-01", "2026-11-13"))
    st = status("2026-11-12", "2026-11-12", "2026-11-12")
    cfg = {"hold": 3, "trend_window": 63, "incomplete_after_days": 3, "spread_duration": 7.0, "delay": 1, "freeze_date": None, "tripwire_call_loss_bp": None}
    no_gate = pd.DataFrame({"date": pd.to_datetime([]), "series": [], "recorded_at": []})
    r = reading.build(comp, theme_z, st, target, INPUTS, cfg, SMAP, pd.Timestamp("2026-11-13"), no_gate, pd.Series(dtype=int))
    assert r["asof"] == pd.Timestamp("2026-11-12") and r["raw_call"] == 1 and r["model_score"] == 1
    assert r["model_since"] == pd.Timestamp("2026-06-01") and r["next_decision"] == pd.Timestamp("2026-12-01")
    assert r["submitted_score"] is None and r["crosscheck"] == "silent" and r["pending"] == [] and r["expired"] == []
    gate = pd.DataFrame({"date": [pd.Timestamp("2026-06-01")], "series": ["DGS10"], "recorded_at": [pd.Timestamp("2026-06-04")]})
    r2 = reading.build(comp, theme_z, st, target, INPUTS, cfg, SMAP, pd.Timestamp("2026-11-13"), gate, pd.Series(dtype=int))
    assert r2["model_since"] == pd.Timestamp("2026-07-01")                      # the June decision made no change


def test_render_names_every_part_of_the_reading():
    r = {"asof": pd.Timestamp("2026-11-05"), "inputs": reading.completeness(status("2026-11-05", "2026-11-05", "2026-11-05"), INPUTS, SMAP, pd.Timestamp("2026-11-05"), CAL),
         "pending": [(pd.Timestamp("2026-11-02"), "expired", "EFFR"), (pd.Timestamp("2026-12-01"), "pending", "DGS10")],
         "notes": {"^GSPC": "STALE: download failed, using cache"}, "target_asof": pd.Timestamp("2026-11-04"),
         "composite": 0.86, "theme_z": {"A": 1.2, "B": -0.3}, "raw_call": -1,
         "model_score": -1, "model_since": pd.Timestamp("2026-09-01"), "next_decision": pd.Timestamp("2026-12-01"), "change_allowed_next": True,
         "crosscheck": "agrees", "submitted_score": 0, "submitted_since": pd.Timestamp("2026-08-03"),
         "forward": {"model_only": 12.0, "as_submitted": 0.0, "months": 1.0}, "tripwires": []}
    text = reading.render(r)
    for part in ("2026-11-05", "composite +0.86", "model score -1", "since 2026-09-01", "cross-check agrees", "as submitted 0",
                 "decision of 2026-12-01 is pending: waiting for DGS10", "decision of 2026-11-02 expired: EFFR did not arrive",
                 "inputs last observed: 2026-11-05 (DGS10, EFFR, ^GSPC)", "input note, ^GSPC: STALE: download failed, using cache",
                 "target observed to 2026-11-04 (behind the reading date", "forward record since", "model only +12bp", "tripwires: none"):
        assert part in text
    assert "tripwires: call loss, cross-check" in reading.render(r | {"tripwires": ["call loss", "cross-check"]})
    quiet = reading.render(r | {"notes": {}, "pending": [], "target_asof": pd.Timestamp("2026-11-05")})
    assert "input note" not in quiet and "decision of" not in quiet and "target observed to 2026-11-05\n" in quiet


def build_args(dgs10="2026-11-12"):
    idx = pd.bdate_range("2026-01-01", "2026-11-13")
    cfg = {"hold": 3, "trend_window": 63, "incomplete_after_days": 3, "spread_duration": 7.0, "delay": 1, "freeze_date": None, "tripwire_call_loss_bp": None}
    no_gate = pd.DataFrame({"date": pd.to_datetime([]), "series": [], "recorded_at": []})
    return (pd.Series(1.0, index=idx), pd.DataFrame({"A": 0.5}, index=idx), status(dgs10, "2026-11-12", "2026-11-12"),
            pd.Series(1.0, index=pd.bdate_range("2015-01-01", "2026-11-13")), INPUTS, cfg, SMAP, pd.Timestamp("2026-11-13"), no_gate, pd.Series(dtype=int))


def test_build_reports_every_decision_date_left_undecided_by_an_outage():
    r = reading.build(*build_args(dgs10="2026-09-30"))                          # one input stopped before two decision dates
    assert r["asof"] == pd.Timestamp("2026-09-30")
    assert r["expired"] == [(pd.Timestamp("2026-10-01"), "DGS10"), (pd.Timestamp("2026-11-02"), "DGS10")]
    assert [p[1] for p in r["pending"]] == ["expired", "expired"]
    late = reading.build(*build_args(dgs10="2026-10-30"))                       # the November decision is two trading days old on 11-04
    args = list(build_args(dgs10="2026-10-30"))
    args[7] = pd.Timestamp("2026-11-04")
    assert late["expired"] == [(pd.Timestamp("2026-11-02"), "DGS10")] and reading.build(*args)["pending"] == [(pd.Timestamp("2026-11-02"), "pending", "DGS10")]


def test_shadow_schedule_moves_on_the_day_and_never_touches_the_model_score():
    args = list(build_args())
    idx = args[0].index
    comp = pd.Series(1.0, index=idx)
    comp.loc["2026-06-15":] = -1.0                                              # the raw call turns to +1 in mid-June
    args[0] = comp
    plain = reading.build(*args)
    r = reading.build(*args, shadow={"hold_days": 63, "shadow_since": "2026-06-01"})
    sh = r["shadow"]
    assert plain["shadow"] is None and r["model_score"] == plain["model_score"] == 1 and r["model_since"] == plain["model_since"] == pd.Timestamp("2026-07-01")
    assert sh["score"] == 1 and sh["since"] == pd.Timestamp("2026-06-15") and sh["change_allowed_next"] and sh["from"] == pd.Timestamp("2026-06-01")
    assert sh["money"] > sh["model_money"]                                      # long on a flat spread from mid-June earns carry; the model waits for July
    held = reading.build(*args, shadow={"hold_days": 200, "shadow_since": "2026-06-01"})["shadow"]
    assert held["since"] == idx[200] and held["score"] == 1 and not held["change_allowed_next"]   # the hold counts trading days
    text = reading.render(r)
    assert "shadow schedule (any trading day, 63-day hold; no vote): +1 since 2026-06-15, a change is allowed; since 2026-06-01: shadow" in text
    assert "shadow schedule" not in reading.render(plain)


def test_build_refuses_a_pull_that_ends_before_a_reading_already_recorded():
    assert reading.build(*build_args(), recorded=pd.Timestamp("2026-11-12"))["asof"] == pd.Timestamp("2026-11-12")
    with pytest.raises(reading.ReadingError, match="2026-11-12 is already recorded, but DGS10 now ends before it"):
        reading.build(*build_args(dgs10="2026-11-05"), recorded=pd.Timestamp("2026-11-12"))


def test_build_refuses_a_reading_made_from_fewer_factors():
    idx = pd.bdate_range("2026-01-01", "2026-11-13")
    z = pd.DataFrame({"B1": 0.3, "D3": 0.1}, index=idx)
    assert reading.build(*build_args(), factor_z=z)["asof"] == pd.Timestamp("2026-11-12")
    z.loc["2026-11-12", "D3"] = float("nan")
    with pytest.raises(reading.ReadingError, match=r"no value on 2026-11-12 for factor\(s\) D3"):
        reading.build(*build_args(), factor_z=z)


def test_build_adds_the_forward_record_and_tripwires_once_a_freeze_date_is_set():
    idx = pd.bdate_range("2026-01-01", "2026-11-13")
    comp = pd.Series(1.0, index=idx)
    target = pd.Series(1.0, index=idx)
    st = status("2026-11-12", "2026-11-12", "2026-11-12")
    cfg = {"hold": 3, "trend_window": 63, "incomplete_after_days": 3, "spread_duration": 7.0, "delay": 1, "freeze_date": "2026-06-01",
           "tripwire_call_loss_bp": -233}
    no_gate = pd.DataFrame({"date": pd.to_datetime([]), "series": [], "recorded_at": []})
    r = reading.build(comp, pd.DataFrame({"A": 0.5}, index=idx), st, target, INPUTS, cfg, SMAP, pd.Timestamp("2026-11-13"), no_gate, pd.Series(dtype=int))
    assert r["forward"]["since"] == pd.Timestamp("2026-06-01") and r["forward"]["model_only"] < 0 and r["forward"]["as_submitted"] == 0.0
    assert r["tripwires"] == []                                               # short at a flat 100bp only gives up carry
    assert reading.build(comp, pd.DataFrame({"A": 0.5}, index=idx), st, target, INPUTS, cfg | {"freeze_date": None}, SMAP,
                         pd.Timestamp("2026-11-13"), no_gate, pd.Series(dtype=int))["forward"] is None
