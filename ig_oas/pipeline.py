"""Every input series on the point-in-time trading calendar, for the daily reading."""
import pandas as pd

from ig_oas.config import ROOT, load_bloomberg_config
from ig_oas.data import bbg_store
from ig_oas.data.load import load_bloomberg, load_source, require_all
from ig_oas.data.panel import build_panel, ffill_limits, trading_calendar
from ig_oas.data.providers import fred

SOURCES = ("fred", "yfinance")


def build_panel_with_status(settings: dict, series_map: dict, run_date: pd.Timestamp) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The panel and one status row per series (last_obs, error, note)."""
    released, status = {}, []
    if settings["input_source"] == "bloomberg":                               # no FRED key and no network: files only
        store = ROOT / load_bloomberg_config()["store"]
        for sid, spec in series_map.items():
            released[sid], row = load_bloomberg(sid, spec, store)
            status.append(pd.DataFrame([row]))
    elif settings["input_source"] == "home":
        client = fred.get_client()
        for source in SOURCES:
            s, st = load_source(source, series_map, settings, client, ROOT)
            released.update(s)
            status.append(st)
    else:
        raise ValueError(f"input_source must be home or bloomberg, not {settings['input_source']}")
    status = pd.concat(status, ignore_index=True)
    require_all(series_map, released, status)
    cal = trading_calendar(settings["panel_start"], run_date)
    return build_panel(released, cal, settings["derived"], ffill_limits(series_map)), status


BLOOMBERG_TARGET = ("LUACOAS", "BBG_IG_OAS")      # the target id the Bloomberg index is stored under, and its series in config/bloomberg.yaml


def new_target_values(cfg: dict, settings: dict) -> tuple[pd.DataFrame, str]:
    """The newest observations of the target (columns date, value, in percent) and the name of their source, for the
    append-only target store. With Bloomberg inputs the target must be the Bloomberg index under its own id: values of
    one index are never appended to the history of another."""
    if settings["input_source"] == "home":
        return fred.fetch_latest(fred.get_client(), cfg["target"]), "fred"
    target_id, series_id = BLOOMBERG_TARGET
    if cfg["target"] != target_id:
        raise ValueError(f"input_source is bloomberg but the target in config/score.yaml is {cfg['target']}, not {target_id}: "
                         "switch the target first (copilot-implement.md, Phase 3)")
    obs = bbg_store.read(ROOT / load_bloomberg_config()["store"], series_id)
    if obs.empty:
        raise ValueError(f"no Bloomberg data for the target: run scripts/bbg_pull.py backfill target")
    return bbg_store.daily_part(obs)[["date", "value"]], "bloomberg"         # month-end values of the early years are left out
