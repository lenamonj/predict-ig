"""Transfer check for a new machine or a new data source: is this the model the evidence was written for?

Builds the composite from this machine's inputs and compares it with what is committed in research/09_six_month.md:
  score     the score on every monthly decision date of the report against the report's calls (accept at 97% or more)
  readings  the composite, each theme and each of the 20 factors against the home model's readings on the same dates
            (config/reference_readings.csv). No pass mark: a CHECK names the factor and its inputs, so a wrong input
            series can be found by name
  money     money a year over the development sample on this machine's target against the report's figures (accept
         within 20%). Where the index history begins later than the evidence's, the comparison is with the figures
         measured at home on the same shorter window (config/challenger.yaml, reproduce_from).
Tolerances: docs/model/model_document.md, section 10. Reads and prints; it writes nothing but the cache of pulled series.

Usage: python scripts/transfer_check.py
"""
import json
import sys

import pandas as pd

from ig_oas.backtest import evidence, reference
from ig_oas.config import CONFIG_DIR, ROOT, load_challenger_config, load_score_config, load_series_map, load_settings
from ig_oas.data import target_store
from ig_oas.data.panel import on_calendar
from ig_oas.models import direction, score
from ig_oas.pipeline import build_panel_with_status
from ig_oas.scoring.scorecard import raw_inputs

MIN_AGREEMENT = 0.97      # share of monthly decision dates on which the score equals the committed call
MAX_MONEY_GAP = 0.20      # relative difference in money a year from the committed figure


def verdict(passed: bool) -> str:
    return "PASS" if passed else "STOP"


def main() -> int:
    cfg, settings = load_score_config(), load_settings()
    pins = {name: json.loads((CONFIG_DIR / f"{name}_pin.json").read_text(encoding="utf-8")) for name in ("composite", "target")}
    panel, _ = build_panel_with_status(settings, load_series_map(), pd.Timestamp.today().normalize())
    res = direction.run(panel, settings, cfg["composite"])
    composite = res["composite"]

    committed = evidence.committed_calls((ROOT / cfg["paths"]["report"]).read_text(encoding="utf-8"))
    dates = score.decision_dates(panel.index)
    dates = dates[(dates >= committed.index[0]) & (dates <= pd.Timestamp(pins["composite"]["last"]))]   # what the report covers
    here = score.score_on(composite, dates, cfg["hold"])
    same = here == committed.reindex(here.index, method="ffill")
    ok = len(here) == len(dates) and same.mean() >= MIN_AGREEMENT
    print(f"score: equal to the committed call on {int(same.sum())} of {len(dates)} monthly decision dates ({same.sum() / len(dates):.1%}), "
          f"{dates[0].date()} to {dates[-1].date()}; needs {MIN_AGREEMENT:.0%}: {verdict(ok)}")
    if not same.all():
        print("  dates that differ: " + ", ".join(str(d.date()) for d in here.index[~same]))

    ref = reference.load()
    names = {f["id"]: f"{f['name']} (inputs: {', '.join(raw_inputs(f, settings['derived']))})" for f in res["library"]["factors"]}
    names.update({t: f"theme, {spec['name']}" for t, spec in res["library"]["themes"].items()})
    print("\n".join(reference.report(reference.gaps(reference.readings(res, ref.index), ref), names)))

    stored = target_store.read(ROOT / cfg["paths"]["target_store"], cfg["target"])
    first, end = pd.Timestamp(pins["target"]["first"]), pd.Timestamp(cfg["dev_end"])
    want, window = reference.committed_money(load_challenger_config(), stored.index[0], first)
    if want is None:
        print(f"money: not run. The stored history of {cfg['target']} starts on {stored.index[0].date()}; there are committed figures "
              f"for a history from {first.date()} and from {', '.join(load_challenger_config().get('reproduce_from', {}))}")
        return 0 if ok else 1
    target = on_calendar(stored.loc[max(first, stored.index[0]):], panel.index)
    tables = evidence.build(composite.loc[:end], panel["BAA_LT"].loc[:end], target.loc[:end], cfg, None, end)
    got = {"first_of_month": tables["headline"].loc["composite", "money_py"],
           "phase_mean": tables["phases"].loc[tables["phases"]["rule"] == "composite", "money_py"].mean()}
    for name, label in (("first_of_month", "first-of-month schedule"), ("phase_mean", "mean of the 21 decision days")):
        figure = want[name]
        gap = got[name] / figure - 1.0
        ok = ok and abs(gap) <= MAX_MONEY_GAP
        print(f"money a year on {cfg['target']}, {label}, {window}: {got[name]:.0f}bp (committed {figure}, {gap:+.1%}); "
              f"within {MAX_MONEY_GAP:.0%}: {verdict(abs(gap) <= MAX_MONEY_GAP)}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
