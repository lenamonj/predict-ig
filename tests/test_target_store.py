import pandas as pd
import pytest

from ig_oas.data import target_store as ts

NOW = pd.Timestamp("2026-11-13 20:00")


def obs(dates, values):
    return pd.DataFrame({"date": pd.to_datetime(dates), "value": values})


def test_append_is_idempotent_and_read_is_sorted(tmp_path):
    n1 = ts.append(tmp_path, "X", obs(["2020-01-03", "2020-01-02"], [1.1, 1.0]), "a", NOW)
    n2 = ts.append(tmp_path, "X", obs(["2020-01-02", "2020-01-03"], [1.0, 1.1]), "b", NOW)
    s = ts.read(tmp_path, "X")
    assert (n1, n2) == (2, 0)
    assert list(s.index) == list(pd.to_datetime(["2020-01-02", "2020-01-03"])) and s.tolist() == [1.0, 1.1]
    assert pd.read_parquet(ts.store_file(tmp_path, "X"))["source"].tolist() == ["a", "a"]   # first source is kept


def test_changed_past_value_raises_and_names_the_date(tmp_path):
    ts.append(tmp_path, "X", obs(["2020-01-02"], [1.0]), "a", NOW)
    with pytest.raises(ts.TargetStoreError, match="2020-01-02"):
        ts.append(tmp_path, "X", obs(["2020-01-02"], [1.01]), "b", NOW)
    assert ts.read(tmp_path, "X").tolist() == [1.0]


def test_filled_blank_day_is_inserted(tmp_path):
    ts.append(tmp_path, "X", obs(["2020-01-02", "2020-01-06"], [1.0, 1.2]), "a", NOW)
    assert ts.append(tmp_path, "X", obs(["2020-01-03"], [1.1]), "b", NOW) == 1
    assert ts.read(tmp_path, "X").tolist() == [1.0, 1.1, 1.2]


def test_weekend_print_is_kept_in_the_store(tmp_path):
    ts.append(tmp_path, "X", obs(["2020-02-28", "2020-02-29"], [1.0, 1.01]), "a", NOW)   # Saturday month-end print
    assert len(ts.read(tmp_path, "X")) == 2


def test_nan_is_dropped_and_missing_series_raises(tmp_path):
    assert ts.append(tmp_path, "X", obs(["2020-01-02", "2020-01-03"], [1.0, float("nan")]), "a", NOW) == 1
    with pytest.raises(ts.TargetStoreError, match="Y"):
        ts.read(tmp_path, "Y")


def test_gaps():
    s = pd.Series([1.0, 1.0, 1.0], index=pd.to_datetime(["2020-01-02", "2020-01-03", "2020-01-20"]))
    assert ts.gaps(s, max_days=5) == [(pd.Timestamp("2020-01-03"), pd.Timestamp("2020-01-20"), 17)]
