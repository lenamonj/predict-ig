"""The Bloomberg pull with a made-up terminal: budget, order of work, checks and storage. No blpapi, no network."""
import pandas as pd
import pytest

from ig_oas.data import bbg_plan as P
from ig_oas.data import bbg_store as B

T = pd.Timestamp
TODAY = T("2026-11-25")


def config(max_points: int = 200_000) -> dict:
    series = {sid: {"role": role, "ticker": f"{sid} Index", "field": "PX_LAST", "scale": 0.01, "range": [0.1, 9.0], "confirmed": True}
              for sid, role in (("TGT", "target"), ("AAA", "candidate"), ("BBB", "candidate"))}
    series["NOPE"] = {**series["AAA"], "confirmed": False}
    series["BLANK"] = {**series["AAA"], "field": None}
    return {"budget": {"window_hours": 24, "max_points_per_window": max_points, "max_rows_per_request": 4_000, "max_requests_per_window": 500,
                       "daily_overlap_days": 10},
            "store": "data/bbg", "usage_log": "data/bbg/usage_log.csv", "restatement_log": "data/bbg/restatements.csv",
            "history_start": "1996-12-31", "series": series}


class Terminal:
    """Answers every request with 100.0 on each weekday asked for, and remembers what it was asked."""
    def __init__(self, value: float = 100.0):
        self.value, self.asked = value, []

    def __call__(self, ticker, field, start, end):
        self.asked.append((ticker, start, end))
        return [(d, self.value) for d in pd.bdate_range(start, end)]


def test_unconfirmed_and_incomplete_series_are_never_requested(tmp_path):
    cfg, term = config(), Terminal()
    out = P.run(cfg, "verify", term, tmp_path, TODAY)
    assert {t for t, _, _ in term.asked} == {"TGT Index", "AAA Index", "BBB Index"}
    assert out["refused"] == {"NOPE": "not confirmed on the terminal", "BLANK": "no field"}
    assert out["rows"]["series"].tolist() == ["TGT", "AAA", "BBB"] and (out["rows"]["last_value"] == 1.0).all()   # 100bp stored as 1.00
    assert not (tmp_path / "data/bbg/TGT.parquet").exists() and out["used"]["requests"] == 3                       # verify stores nothing, and is charged


def test_backfill_stops_at_the_budget_and_resumes_without_asking_twice(tmp_path):
    cfg, term = config(max_points=12_000), Terminal()
    clock = iter(pd.date_range("2026-11-25 18:00", periods=500, freq="s"))
    first = P.run(cfg, "backfill", term, tmp_path, TODAY, now=lambda: next(clock))
    assert "budget reached" in first["stopped"] and first["rows"]["status"].tolist() == ["ok", "stopped by the budget"]
    assert len(term.asked) == 3 and first["used"]["points"] <= 12_000                # nothing was sent after the budget said no
    assert len(B.read(tmp_path / "data/bbg", "TGT")) == B.planned_rows(T("1996-12-31"), TODAY - pd.Timedelta(days=1))      # through yesterday: today is not final

    later = iter(pd.date_range("2026-11-27 18:00", periods=500, freq="s"))            # the 24 hours have passed
    second = P.run(cfg, "backfill", term, tmp_path, TODAY, now=lambda: next(later))
    assert second["rows"].set_index("series")["status"]["AAA"] == "ok"
    aaa = [(a, b) for t, a, b in term.asked if t == "AAA Index"]
    assert aaa[0] == ("19961231", "20120430") and aaa[1][0] == "20120420"             # the stored window is not pulled again; only its last days overlap
    assert second["rows"].set_index("series")["added"]["TGT"] == 0                    # the target only asked for its newest days


def test_a_value_outside_its_range_writes_nothing_and_a_bad_target_stops_the_run(tmp_path):
    cfg = config()
    out = P.run({**cfg, "series": {k: v for k, v in cfg["series"].items() if k != "TGT"}}, "backfill", Terminal(value=10_000.0), tmp_path, TODAY)
    assert out["rows"]["status"].str.startswith("FAILED: AAA: 100.0 on 1996-12-31 is outside the plausible range").iloc[0]
    assert not (tmp_path / "data/bbg/AAA.parquet").exists() and out["used"]["requests"] == 2   # both candidates were asked and charged
    with pytest.raises(P.PullError, match="TGT"):
        P.run(cfg, "backfill", Terminal(value=10_000.0), tmp_path, TODAY)


def test_validate_names_each_kind_of_bad_answer():
    spec = {"scale": 1.0, "range": [0, 10]}
    with pytest.raises(P.PullError, match="no rows"):
        P.validate("S", spec, [], TODAY)
    with pytest.raises(P.PullError, match="not strictly increasing"):
        P.validate("S", spec, [(T("2026-11-24"), 1.0), (T("2026-11-23"), 1.0)], TODAY)
    with pytest.raises(P.PullError, match="the last day asked for"):
        P.validate("S", spec, [(T("2026-11-26"), 1.0)], TODAY)
    assert P.validate("S", spec, [(T("2026-11-24 17:00"), 1.0)], TODAY)["date"].iloc[0] == T("2026-11-24")


def test_daily_adds_new_days_logs_a_restatement_and_keeps_the_stored_value(tmp_path):
    cfg = config()
    P.run(cfg, "backfill", Terminal(), tmp_path, T("2026-11-20"), roles=("target",))
    out = P.run(cfg, "daily", Terminal(value=101.0), tmp_path, TODAY)
    rows = out["rows"].set_index("series")
    assert rows.at["TGT", "added"] == 3 and rows.at["TGT", "restated"] == 9 and rows.at["AAA", "status"] == "nothing stored yet: run backfill first"
    stored = B.read(tmp_path / "data/bbg", "TGT").set_index("date")["value"]
    assert stored[T("2026-11-19")] == 1.0 and stored[T("2026-11-20")] == pytest.approx(1.01) and TODAY not in stored.index      # no value for today is ever stored
    log = pd.read_csv(tmp_path / "data/bbg/restatements.csv")
    assert len(log) == 9 and set(log["series"]) == {"TGT"} and log["stored"].eq(1.0).all()


def test_a_series_that_begins_after_the_home_series_is_named(tmp_path):
    cfg = config()
    cfg["series"]["AAA"]["need_by"], cfg["series"]["BBB"]["need_by"] = "1990-01-02", "1996-12-31"

    def from_1996(ticker, field, start, end):
        return [(d, 100.0) for d in pd.bdate_range(max(T(start), T("1996-12-31")), end)]

    rows = P.run({**cfg, "history_start": "1986-01-02"}, "backfill", from_1996, tmp_path, TODAY, roles=("candidate",))["rows"].set_index("series")
    assert rows.at["AAA", "status"] == "LATE START: begins 1996-12-31, the home series begins 1990-01-02" and rows.at["BBB", "status"] == "ok"
    assert str(rows.at["BBB", "first"]) == "1996-12-31" and rows.at["AAA", "added"] > 7000        # the data is stored all the same


def test_a_timeout_is_retried_once_and_charged_twice(tmp_path):
    calls = []

    def flaky(ticker, field, start, end):
        calls.append(ticker)
        if len(calls) == 1:
            raise TimeoutError("no response")
        return [(d, 100.0) for d in pd.bdate_range(start, end)]

    out = P.run(config(), "verify", flaky, tmp_path, TODAY, roles=("target",))
    assert out["rows"]["status"].tolist() == ["ok"] and len(calls) == 2 and out["used"]["requests"] == 2

    def dead(ticker, field, start, end):
        raise TimeoutError("no response")

    with pytest.raises(TimeoutError):
        P.run(config(), "verify", dead, tmp_path, TODAY, roles=("target",))
    assert P.run(config(), "verify", dead, tmp_path, TODAY, roles=("candidate",))["rows"]["status"].str.startswith("FAILED").all()
