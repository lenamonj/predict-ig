"""Feed the target store.

Usage: python scripts/target_import.py file <history.parquet>             one-off import of an index history file
       python scripts/target_import.py fred                               append FRED's newest values
       python scripts/target_import.py bloomberg                          append the stored Bloomberg index (input_source: bloomberg)
"""
import sys
from pathlib import Path

import pandas as pd

from ig_oas.config import ROOT, load_score_config, load_settings
from ig_oas.data import target_store
from ig_oas.data.providers import fred
from ig_oas.pipeline import new_target_values


def add(obs: pd.DataFrame, source: str) -> None:
    cfg = load_score_config()
    store = ROOT / cfg["paths"]["target_store"]
    n = target_store.append(store, cfg["target"], obs, source, pd.Timestamp.now().floor("s"))
    s = target_store.read(store, cfg["target"])
    print(f"{cfg['target']}: {n} rows added from {source}; {len(s)} stored, {s.index[0].date()} to {s.index[-1].date()}, last value {s.iloc[-1]}")
    print(f"gaps longer than 5 days: {target_store.gaps(s) or 'none'}")


def main(argv: list[str]) -> None:
    if argv[:1] == ["file"] and len(argv) == 2:
        long = pd.read_parquet(Path(argv[1]))
        add(long.loc[long["series_id"] == load_score_config()["target"], ["date", "value"]], "file")
    elif argv == ["fred"] and load_settings()["input_source"] != "home":
        sys.exit("the fred mode is for the home sources only: input_source is not home, so use the bloomberg mode")
    elif argv == ["fred"]:
        add(fred.fetch_latest(fred.get_client(), load_score_config()["target"]), "fred")
    elif argv == ["bloomberg"]:
        add(*new_target_values(load_score_config(), load_settings()))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
