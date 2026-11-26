import numpy as np
import pandas as pd
import pytest

from ig_oas.backtest import forward, money
from ig_oas.models import score

IDX = pd.bdate_range("2024-01-01", "2026-12-31")
OAS = pd.Series(np.linspace(1.0, 2.0, len(IDX)), index=IDX)             # steadily wider
DATES = score.decision_dates(IDX)
FREEZE = pd.Timestamp("2026-01-02")


def test_forward_record_counts_from_the_freeze_date_for_both_records():
    model = pd.Series(-1, index=DATES)
    submitted = pd.Series([0], index=[pd.Timestamp("2025-06-02")])
    r = forward.record(model, submitted, OAS, 7.0, 1, FREEZE)
    expected = money.pnl(model, OAS, 7.0, 1).loc[FREEZE:].sum()
    assert r["model_only"] == pytest.approx(expected) and r["model_only"] > 0 and r["as_submitted"] == 0.0


def test_as_submitted_money_follows_the_submitted_score_from_the_close_of_its_own_date():
    model = pd.Series(-1, index=DATES)
    day = pd.Timestamp("2026-03-02")
    submitted = pd.Series([0, 1], index=[pd.Timestamp("2025-06-02"), day])
    r = forward.record(model, submitted, OAS, 7.0, 1, FREEZE)
    expected = money.pnl(pd.Series([1], index=[day]), OAS, 7.0, 0).sum()      # long from the close of 2026-03-02, no delay
    assert r["as_submitted"] == pytest.approx(expected) and r["as_submitted"] < 0   # long while spreads widen
    weekend = pd.Series([1], index=[pd.Timestamp("2026-02-28")])            # a Saturday entry counts from the next trading day
    assert forward.record(model, weekend, OAS, 7.0, 1, FREEZE)["as_submitted"] == pytest.approx(expected)


def test_call_loss_tripwire_measures_the_standing_call_from_its_own_start():
    model = pd.Series(1, index=DATES)                                   # long while spreads widen
    quiet = pd.Series(0, index=DATES)
    assert "call loss" in forward.tripwires(model, OAS, 7.0, 1, FREEZE, quiet, -100.0, IDX[-1])
    assert "call loss" not in forward.tripwires(pd.Series(-1, index=DATES), OAS, 7.0, 1, FREEZE, quiet, -100.0, IDX[-1])


def test_24_month_tripwire_is_silent_until_the_forward_record_is_long_enough():
    model = pd.Series(1, index=DATES)
    assert "24 months" not in forward.tripwires(model, OAS, 7.0, 1, FREEZE, pd.Series(0, index=DATES), -1e9, IDX[-1])


def test_24_month_tripwire_fires_when_the_model_did_worse_than_its_own_displaced_paths():
    rng = np.random.default_rng(0)
    oas = pd.Series(1.5 + np.cumsum(rng.normal(0, 0.01, len(IDX))), index=IDX)
    month = oas.reindex(DATES)
    wrong = pd.Series(np.where((month.shift(-1) - month).fillna(0) > 0, 1, -1), index=DATES)   # long into every month that widens
    quiet, start = pd.Series(0, index=DATES), pd.Timestamp("2024-01-02")
    assert "24 months" in forward.tripwires(wrong, oas, 7.0, 0, start, quiet, -1e9, IDX[-1])
    assert "24 months" not in forward.tripwires(-wrong, oas, 7.0, 0, start, quiet, -1e9, IDX[-1])
    assert "24 months" not in forward.tripwires(wrong, oas, 7.0, 0, pd.Timestamp("2025-06-02"), quiet, -1e9, IDX[-1])   # record too short


def test_cross_check_tripwire_needs_three_disagreements_running_after_the_freeze():
    model = pd.Series(1, index=DATES)
    against = pd.Series(-1, index=DATES)
    assert "cross-check" in forward.tripwires(model, OAS, 7.0, 1, FREEZE, against, -1e9, IDX[-1])
    assert "cross-check" not in forward.tripwires(model, OAS, 7.0, 1, FREEZE, against, -1e9, pd.Timestamp("2026-02-27"))
    mixed = against.copy()
    mixed.iloc[-2] = 0
    assert "cross-check" not in forward.tripwires(model, OAS, 7.0, 1, FREEZE, mixed, -1e9, IDX[-1])
