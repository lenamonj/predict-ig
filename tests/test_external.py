import pandas as pd
import pytest

from ig_oas.data import external as X


def test_sf_news_reads_the_data_sheet_and_rejects_other_layouts(tmp_path):
    good = tmp_path / "good.xlsx"
    pd.DataFrame({"date": pd.to_datetime(["1980-01-01", "1980-01-02"]), "News Sentiment": [-0.04, 0.11]}).to_excel(good, sheet_name="Data", index=False)
    s = X.sf_news(good)
    assert s.name == "SF_NEWS" and s.index[0] == pd.Timestamp("1980-01-01") and s.tolist() == [-0.04, 0.11]
    bad = tmp_path / "bad.xlsx"
    pd.DataFrame({"date": pd.to_datetime(["1980-01-01"]), "other": [1.0]}).to_excel(bad, sheet_name="Data", index=False)
    with pytest.raises(X.ExternalDataError):
        X.sf_news(bad)


def test_epu_daily_builds_dates_and_drops_a_text_footer(tmp_path):
    f = tmp_path / "epu.csv"
    f.write_text("day,month,year,daily_policy_index\n1,1,1985,103.83\n2,1,1985,296.43\nSource: somebody,,,\n", encoding="utf-8")
    s = X.epu_daily(f)
    assert s.index.tolist() == [pd.Timestamp("1985-01-01"), pd.Timestamp("1985-01-02")] and s.tolist() == [103.83, 296.43]
    f.write_text("d,m,y,v\n1,1,1985,1\n", encoding="utf-8")
    with pytest.raises(X.ExternalDataError):
        X.epu_daily(f)


def test_epu_historical_reads_year_month_and_drops_the_source_line(tmp_path):
    f = tmp_path / "hist.xlsx"
    pd.DataFrame({"Year": [1900, 1900, "Source: authors"], "Month": [1, 2, None], "Index": [188.8, 163.5, None]}).to_excel(f, sheet_name="Historical EPU", index=False)
    s = X.epu_historical(f)
    assert s.index.tolist() == [pd.Timestamp("1900-01-01"), pd.Timestamp("1900-02-01")] and s.tolist() == [188.8, 163.5]


def test_available_shows_a_value_only_after_its_lag():
    s = pd.Series([1.0, 2.0, 3.0], index=pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-10"]), name="SF_NEWS")
    cal = pd.bdate_range("2020-01-01", "2020-01-20")
    out = X.available(s, 8, cal)
    assert out.name == "SF_NEWS" and out.loc[:"2020-01-08"].isna().all()         # nothing is usable for eight days
    assert out.at[pd.Timestamp("2020-01-09")] == 1.0 and out.at[pd.Timestamp("2020-01-10")] == 2.0
    assert out.at[pd.Timestamp("2020-01-17")] == 2.0 and out.at[pd.Timestamp("2020-01-20")] == 3.0   # 01-18 is a Saturday


def test_splice_keeps_the_earliest_vintage_and_only_extends_it():
    old = pd.Series([1.0, 2.0], index=pd.to_datetime(["2020-01-01", "2020-01-02"]))
    new = pd.Series([9.0, 9.0, 3.0], index=pd.to_datetime(["2020-01-01", "2020-01-02", "2020-01-03"]))
    assert X.splice(old, new).tolist() == [1.0, 2.0, 3.0]
