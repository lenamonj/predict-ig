"""The model's inputs and target read from Bloomberg files (input_source: bloomberg), on made-up files.
No terminal, no network, no FRED key."""
import sys

import numpy as np
import pandas as pd
import pytest

from ig_oas import pipeline
from ig_oas.config import load_bloomberg_config, load_score_config, load_series_map, load_settings
from ig_oas.data import bbg_store
from ig_oas.data import load
from ig_oas.data.load import MissingInputError, load_bloomberg
from ig_oas.data.providers import yfinance_provider
from ig_oas.models import direction as D

BBG = load_bloomberg_config()
T = pd.Timestamp


def test_every_model_input_names_a_bloomberg_input_series():
    inputs = {sid for sid, spec in BBG["series"].items() if spec["role"] == "input"}
    named = set()
    for spec in load_series_map().values():
        named |= set(spec["bbg"] if isinstance(spec["bbg"], list) else [spec["bbg"]])
    assert named == inputs
    assert BBG["series"][pipeline.BLOOMBERG_TARGET[1]]["role"] == "target"


@pytest.fixture()
def store(tmp_path, monkeypatch):
    """A made-up data/bbg under tmp_path holding every input series and the target, and no FRED key anywhere."""
    rng = np.random.default_rng(5)
    dates = pd.bdate_range("2012-01-02", "2026-11-24")
    folder = tmp_path / BBG["store"]
    for i, (sid, spec) in enumerate(BBG["series"].items()):
        if spec["role"] in ("input", "target"):
            values = np.exp(np.cumsum(rng.normal(0, 0.01, len(dates)))) * (3.0 + i)     # later series sit higher: Baa above Treasuries
            bbg_store.append(folder, sid, pd.DataFrame({"date": dates, "value": values}), T("2026-11-24 18:00"))
    monkeypatch.setattr(pipeline, "ROOT", tmp_path)

    def no_key():
        raise AssertionError("FRED must not be asked when the inputs come from Bloomberg")

    monkeypatch.setattr(pipeline.fred, "get_client", no_key)

    def no_yahoo(*args, **kwargs):
        raise AssertionError("Yahoo Finance must not be asked when the inputs come from Bloomberg")

    monkeypatch.setattr(load.yfinance_provider, "fetch", no_yahoo)
    return folder


def test_load_bloomberg_reads_one_series_or_the_difference_of_two(store):
    smap = load_series_map()
    vix, status = load_bloomberg("VIXCLS", smap["VIXCLS"], store)
    stored = bbg_store.read(store, "BBG_VIX").set_index("date")["value"]
    assert np.allclose(vix.to_numpy(), stored.to_numpy()) and vix.index.equals(stored.index)
    assert status["source"] == "bloomberg" and status["series"] == "VIXCLS" and status["last_obs"] == T("2026-11-24").date()
    slope, status = load_bloomberg("T10Y2Y", smap["T10Y2Y"], store)
    ten, two = (bbg_store.read(store, b).set_index("date")["value"] for b in ("BBG_CMT10", "BBG_CMT2"))
    assert np.allclose(slope.to_numpy(), (ten - two).to_numpy()) and status["bbg"] == "BBG_CMT10 less BBG_CMT2" and status["note"] == ""
    funds, _ = load_bloomberg("EFFR", smap["EFFR"], store)
    assert funds.index[0] == T("2012-01-03")                                          # known one day after its date, as at home
    (store / "BBG_CMT2.parquet").unlink()
    with pytest.raises(MissingInputError, match="T10Y2Y: BBG_CMT2 is not under"):
        load_bloomberg("T10Y2Y", smap["T10Y2Y"], store)


@pytest.mark.filterwarnings("ignore:invalid value encountered in log")     # made-up yields can cross
def test_the_panel_and_the_composite_build_from_bloomberg_files_alone(store):
    settings, smap = {**load_settings(), "input_source": "bloomberg"}, load_series_map()
    panel, status = pipeline.build_panel_with_status(settings, smap, T("2026-11-25"))
    assert set(smap) | set(settings["derived"]) <= set(panel.columns) and set(status["source"]) == {"bloomberg"} and len(status) == 17
    assert panel.loc["2026-11-24", list(smap)].notna().all()
    composite = D.run(panel, settings, load_score_config()["composite"])["composite"]
    assert composite.notna().sum() > 1_000
    with pytest.raises(ValueError, match="input_source must be home or bloomberg"):
        pipeline.build_panel_with_status({**settings, "input_source": "work"}, smap, T("2026-11-25"))


def test_the_target_is_fed_from_bloomberg_only_under_its_own_id(store):
    settings, cfg = {**load_settings(), "input_source": "bloomberg"}, load_score_config()
    with pytest.raises(ValueError, match="switch the target first"):
        pipeline.new_target_values({**cfg, "target": "BAMLC0A0CM"}, settings)         # the ICE id, whatever the target is on this machine
    obs, source = pipeline.new_target_values({**cfg, "target": "LUACOAS"}, settings)
    assert source == "bloomberg" and list(obs.columns) == ["date", "value"] and obs["date"].iloc[-1] == T("2026-11-24")
    monthly = pd.DataFrame({"date": pd.date_range("2005-01-31", "2011-11-30", freq="ME"), "value": 1.0})
    bbg_store.append(store, "BBG_IG_OAS", monthly, T("2026-11-24 18:00"))              # month-end values before the daily history
    assert pipeline.new_target_values({**cfg, "target": "LUACOAS"}, settings)[0]["date"].iloc[0] == T("2012-01-02")   # only the daily part is fed
    (store / "BBG_IG_OAS.parquet").unlink()
    with pytest.raises(ValueError, match="backfill target"):
        pipeline.new_target_values({**cfg, "target": "LUACOAS"}, settings)


def test_the_setting_names_one_of_the_two_sources():
    assert load_settings()["input_source"] in ("home", "bloomberg")        # home here; bloomberg once the work machine is switched


def test_yahoo_refuses_to_pull_once_the_inputs_come_from_bloomberg(monkeypatch):
    class NoNetwork:
        def download(self, *args, **kwargs):
            raise AssertionError("a download was attempted")

    monkeypatch.setitem(sys.modules, "yfinance", NoNetwork())
    monkeypatch.setattr(yfinance_provider, "load_settings", lambda: {"input_source": "bloomberg"})
    with pytest.raises(yfinance_provider.YFinanceError, match="Yahoo Finance is switched off"):
        yfinance_provider.fetch("^GSPC")
    monkeypatch.setattr(yfinance_provider, "load_settings", lambda: {"input_source": "home"})
    with pytest.raises(AssertionError, match="a download was attempted"):     # at home the same call does reach the library
        yfinance_provider.fetch("^GSPC")
