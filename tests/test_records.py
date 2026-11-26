import pandas as pd
import pytest

from ig_oas import records

NOW = pd.Timestamp("2026-11-13 20:00")


def test_submit_appends_and_marks_overrides(tmp_path):
    f = tmp_path / "score_log.csv"
    records.submit(f, pd.Timestamp("2026-11-13"), 0, "model not yet reviewed", -1, NOW)
    records.submit(f, pd.Timestamp("2026-12-01"), -1, "following the model", -1, NOW)
    log = pd.read_csv(f)
    assert log["score"].tolist() == [0, -1] and log["override"].tolist() == [True, False]
    assert records.as_submitted(f).to_dict() == {pd.Timestamp("2026-11-13"): 0, pd.Timestamp("2026-12-01"): -1}


def test_submit_rejects_bad_scores_blank_reasons_and_backdating(tmp_path):
    f = tmp_path / "score_log.csv"
    with pytest.raises(ValueError, match="score"):
        records.submit(f, pd.Timestamp("2026-11-13"), 2, "x", -1, NOW)
    with pytest.raises(ValueError, match="reason"):
        records.submit(f, pd.Timestamp("2026-11-13"), 1, "  ", -1, NOW)
    records.submit(f, pd.Timestamp("2026-11-13"), 1, "x", -1, NOW)
    with pytest.raises(ValueError, match="earlier"):
        records.submit(f, pd.Timestamp("2026-11-12"), 1, "x", -1, NOW)


def test_as_submitted_is_empty_without_a_file_and_gate_failures_log_once(tmp_path):
    assert records.as_submitted(tmp_path / "none.csv").empty and records.gate_failures(tmp_path / "none.csv").empty
    g = tmp_path / "gate_log.csv"
    records.log_gate_failure(g, pd.Timestamp("2026-11-02"), "DGS10", NOW)
    records.log_gate_failure(g, pd.Timestamp("2026-11-02"), "DGS10", NOW)
    assert records.gate_failures(g)["date"].tolist() == [pd.Timestamp("2026-11-02")]


def test_tripwires_are_logged_when_they_start_and_when_they_clear(tmp_path):
    f = tmp_path / "tripwire_log.csv"
    assert records.log_tripwires(f, pd.Timestamp("2026-12-01"), [], NOW) == [] and not f.exists()
    assert records.log_tripwires(f, pd.Timestamp("2026-12-02"), ["call loss"], NOW) == [("call loss", "fired")]
    assert records.log_tripwires(f, pd.Timestamp("2026-12-03"), ["call loss"], NOW) == []                    # still firing: nothing new
    assert records.log_tripwires(f, pd.Timestamp("2026-12-04"), ["call loss", "cross-check"], NOW) == [("cross-check", "fired")]
    assert records.log_tripwires(f, pd.Timestamp("2026-12-08"), ["cross-check"], NOW) == [("call loss", "cleared")]
    assert records.log_tripwires(f, pd.Timestamp("2026-12-09"), ["call loss"], NOW) == [("call loss", "fired"), ("cross-check", "cleared")]
    log = records.tripwire_log(f)
    assert log["tripwire"].tolist() == ["call loss", "cross-check", "call loss", "call loss", "cross-check"]
    assert log["state"].tolist() == ["fired", "fired", "cleared", "fired", "cleared"]
    assert log["date"].tolist() == list(pd.to_datetime(["2026-12-02", "2026-12-04", "2026-12-08", "2026-12-09", "2026-12-09"]))
