"""One pull of every input and the reading built from it. Shared by scripts/score_today.py and the notebook.

It reads the target store, the logs and the run history and writes none of them; the only thing a pull writes is the
cache of downloaded series.
"""
import pandas as pd

from ig_oas import reading, records
from ig_oas.config import ROOT, load_challenger_config
from ig_oas.data import target_store
from ig_oas.data.panel import on_calendar
from ig_oas.models import direction
from ig_oas.pipeline import build_panel_with_status


def read(cfg: dict, settings: dict, series_map: dict, today: pd.Timestamp, fresh: bool = False) -> dict:
    """The panel, the provider status, the model's result, the target and the reading. `fresh` ignores the cache.
    Raises reading.ReadingError when the pull cannot support an honest reading."""
    paths = cfg["paths"]
    panel, status = build_panel_with_status({**settings, "cache_max_age_hours": 0} if fresh else settings, series_map, today)
    res = direction.run(panel, settings, cfg["composite"])
    stored = target_store.read(ROOT / paths["target_store"], cfg["target"])
    target, inputs, history = on_calendar(stored, panel.index), reading.model_inputs(cfg, settings), ROOT / paths["run_history"]
    live = [f["id"] for f in res["library"]["factors"] if f["weight"] > 0]
    r = reading.build(res["composite"], res["theme_z"], status, target, inputs, cfg, series_map, today,
                      records.gate_failures(ROOT / paths["gate_log"]), records.as_submitted(ROOT / paths["score_log"]),
                      factor_z=res["out"]["z"][live], recorded=pd.read_parquet(history)["asof"].max() if history.exists() else None,
                      target_asof=stored.index[-1], shadow=load_challenger_config()["schedule"])
    return {"panel": panel, "status": status, "res": res, "target": target, "inputs": inputs, "reading": r}
