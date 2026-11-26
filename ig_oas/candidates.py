"""Candidate factors: series from Bloomberg and FRED that are not in the model. None of them has a vote.

Definitions, signs, weights and the rule that rejects a block are in config/bloomberg.yaml, fixed before any value was
scored. This module puts the stored series on the trading calendar and runs them through the model's own machinery.
It reads the Bloomberg series from the files scripts/bbg_pull.py writes; it never talks to the terminal.
"""
from pathlib import Path

import pandas as pd

from ig_oas.config import ROOT, load_bloomberg_config
from ig_oas.data import bbg_store
from ig_oas.data.load import load_fred
from ig_oas.data.panel import on_calendar
from ig_oas.data.providers import fred
from ig_oas.models import challenger
from ig_oas.scoring.scorecard import compute_factors

DEFAULT_FFILL_DAYS = 10


def bbg_panel(cal: pd.DatetimeIndex, series: dict, store_dir: Path) -> pd.DataFrame:
    """Every stored Bloomberg series on the trading calendar: each value usable from its date plus lag_days (0 unless
    the series says otherwise) and carried forward at most ffill_limit_days calendar days (10 unless it says
    otherwise). A daily series is used from the date it becomes daily. Series with no file are left out."""
    cols = {}
    for sid, spec in series.items():
        obs = bbg_store.read(store_dir, sid)
        if obs.empty:
            continue
        if "ffill_limit_days" not in spec:                    # a series meant to be daily: its month-end years are left out
            obs = bbg_store.daily_part(obs)
        released = pd.Series(obs["value"].to_numpy(dtype=float), index=pd.DatetimeIndex(obs["date"]) + pd.Timedelta(days=spec.get("lag_days", 0)))
        cols[sid] = on_calendar(released, cal, spec.get("ffill_limit_days", DEFAULT_FFILL_DAYS))
    return pd.DataFrame(cols, index=cal)


def fred_panel(cal: pd.DatetimeIndex, fred_series: dict, client, cache_dir: Path, max_age_hours: float) -> pd.DataFrame:
    """The FRED candidates on the trading calendar, pulled like the model's own FRED inputs (same cache, same
    truncation check): each value usable from its date plus lag_days and carried at most ffill_limit_days."""
    cols = {}
    for sid, spec in fred_series.items():
        released, _ = load_fred(spec["series"], {"source": "fred", "lag_days": spec["lag_days"]}, client, cache_dir, max_age_hours)
        cols[sid] = on_calendar(released, cal, spec["ffill_limit_days"])
    return pd.DataFrame(cols, index=cal)


def missing(factors: list[dict], panel: pd.DataFrame) -> list[str]:
    """The inputs of these factors that the panel does not hold, or holds with no value at all."""
    needed = sorted({s for f in factors for s in f["inputs"]})
    return [s for s in needed if s not in panel or panel[s].notna().sum() == 0]


def run(panel: pd.DataFrame, settings: dict, cfg_composite: dict, cand: dict) -> dict:
    """Every candidate and display factor that has its inputs, scored with the model's transforms and z-score, and
    for each block with every input present the frozen composite with that block added.

    factors: raw, z and pressure frames, one column per factor that could be built.
    blocks:  {block: challenger.with_factors result}.  skipped: {block: the inputs it lacks}."""
    tested = [dict(f, block=name) for name, b in cand["blocks"].items() for f in b["factors"]]
    shown = [dict(f, block="display") for f in cand["display_factors"]]
    built = [f for f in tested + shown if not missing([f], panel)]
    blocks, skipped = {}, {}
    for name, b in cand["blocks"].items():
        lacks = missing(b["factors"], panel)
        if lacks:
            skipped[name] = lacks
        else:
            blocks[name] = challenger.with_factors(panel, settings, cfg_composite, b["factors"], b["themes"])
    frames = {k: df.reindex(panel.index) for k, df in compute_factors(built, panel, settings["zscore"]).items()}   # dated even when empty
    return {"defs": {f["id"]: f for f in tested + shown}, "factors": frames, "blocks": blocks, "skipped": skipped}


def load(panel: pd.DataFrame, settings: dict, cfg_composite: dict, root: Path = ROOT) -> dict:
    """The model's panel joined with every candidate series this machine holds, and `run` on it. A machine without a
    FRED key gets no FRED candidates, and `fred_error` says why."""
    cand = load_bloomberg_config()
    wide, fred_error = panel.join(bbg_panel(panel.index, cand["series"], root / cand["store"])), None
    try:
        client = fred.get_client()
    except fred.FredError as e:
        fred_error = str(e)
    else:
        wide = wide.join(fred_panel(panel.index, cand["fred_series"], client, root / settings["paths"]["cache"], settings["cache_max_age_hours"]))
    return {"config": cand, "panel": wide, "fred_error": fred_error, **run(wide, settings, cfg_composite, cand)}
