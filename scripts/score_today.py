"""Today's reading of the six-month IG score.

Pulls fresh inputs (FRED, yfinance; caches under 12 hours old are reused), appends the newest target values to the
target store, prints the reading for the latest date with every input in, and records one history row per date.

A decision date whose reading never completes is logged as "no change" for good, so that is confirmed first on a fresh
pull of every input. If the pull cannot support an honest reading, nothing is logged or recorded.

Usage: python scripts/score_today.py
"""
import sys

import pandas as pd

from ig_oas import daily, reading, records
from ig_oas.config import ROOT, load_score_config, load_series_map, load_settings
from ig_oas.data import target_store
from ig_oas.pipeline import new_target_values


def main() -> None:
    cfg, settings, series_map = load_score_config(), load_settings(), load_series_map()
    paths, today = cfg["paths"], pd.Timestamp.today().normalize()
    try:
        obs, source = new_target_values(cfg, settings)
    except ValueError as e:
        sys.exit(f"NO READING: {e}. Nothing was logged or recorded.")
    target_store.append(ROOT / paths["target_store"], cfg["target"], obs, source, pd.Timestamp.now().floor("s"))
    try:
        d = daily.read(cfg, settings, series_map, today)
        if d["reading"]["expired"]:
            d = daily.read(cfg, settings, series_map, today, fresh=True)
            failed = reading.failed_pulls(d["status"], d["inputs"])
            if failed:
                raise reading.ReadingError(f"a decision looks expired, but {', '.join(failed)} could not be downloaded; nothing is logged until a pull succeeds")
            for day, sid in d["reading"]["expired"]:   # logged once; the model skips that decision from now on
                records.log_gate_failure(ROOT / paths["gate_log"], day, sid, pd.Timestamp.now().floor("s"))
    except reading.ReadingError as e:
        sys.exit(f"NO READING: {e}. Nothing was logged or recorded.")
    r, composite = d["reading"], d["res"]["composite"]
    print(reading.render(r))
    for name, state in records.log_tripwires(ROOT / paths["tripwire_log"], r["asof"], r["tripwires"], pd.Timestamp.now().floor("s")):
        print(f"tripwire log: {name} {state} as of {r['asof'].date()} ({paths['tripwire_log']})")

    history = ROOT / paths["run_history"]
    index = composite.index
    after = pd.read_parquet(history)["asof"].max() if history.exists() else index[index < r["asof"]][-1]
    added = reading.record_all(history, reading.history_rows(composite, r["model"], index[(index > after) & (index <= r["asof"])]))
    print(f"history: {added} row(s) added to {paths['run_history']}")


if __name__ == "__main__":
    main()
