"""Neutral-zone study. Design and the rule that picks a threshold: docs/model/neutral_zone_design.md, fixed before this
run. Offline: frozen snapshot and target store. Run in isolated mode from committed code:

    python -I research/p15_neutral_zone.py dev      the one run; creates research/15_neutral_zone.md

Development sample only. Nothing from 2020 onward is read for any band.
"""
import subprocess
import sys

import pandas as pd

from ig_oas.backtest import band_study as B
from ig_oas.backtest import block_test
from ig_oas.config import ROOT, load_challenger_config, load_score_config, load_settings
from ig_oas.data import snapshot, target_store
from ig_oas.data.panel import on_calendar
from ig_oas.models import direction as D

DESIGN = "docs/model/neutral_zone_design.md"
COLUMNS = {"money_py": "money a year", "ratio": "return to risk", "max_dd": "worst drawdown", "crisis": "money a year, 2007-2009",
           "outside": "money a year, outside 2007-2009", "neutral": "days at 0", "changes_py": "changes a year", "n_calls": "calls",
           "calls_made_money": "calls that made money", "ratio_above": "phases with return to risk above", "money_above": "phases with money above"}
FORMATS = {"money_py": "{:,.0f}", "ratio": "{:.2f}", "max_dd": "{:,.0f}", "crisis": "{:,.0f}", "outside": "{:,.0f}", "neutral": "{:.0%}",
           "changes_py": "{:.2f}", "n_calls": "{:.1f}", "calls_made_money": "{:.0%}", "ratio_above": "{:.0f}", "money_above": "{:.0f}"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def committed() -> str | None:
    return None if git("status", "--porcelain", "--untracked-files=no") else git("rev-parse", "--short", "HEAD")


def md(table: pd.DataFrame) -> str:
    out = pd.DataFrame({COLUMNS[c]: table[c].map(lambda v, c=c: "" if pd.isna(v) else FORMATS[c].format(v)) for c in table.columns if c in COLUMNS})
    return out.to_markdown(disable_numparse=True)


def dev(cfg: dict, ch: dict) -> int:
    band, report, commit = ch["band"], ROOT / ch["band"]["report"], committed()
    if report.exists() or commit is None:
        print("the report exists already, or tracked files are uncommitted: the run is made once, from committed code")
        return 1
    paths, settings, end = cfg["paths"], load_settings(), pd.Timestamp(cfg["dev_end"])
    panel = snapshot.load_panel(ROOT / paths["snapshot_root"], ROOT / paths["snapshot_manifest"]).loc[:end]
    composite = D.run(panel, settings, cfg["composite"])["composite"]
    target = on_calendar(target_store.read(ROOT / paths["target_store"], cfg["target"]).loc[:panel.index[-1]], panel.index)
    baa_lt = panel["BAA_LT"]

    got = block_test.harness(composite, baa_lt, target, cfg, end)
    if got != ch["reproduce"]:
        print(f"STOP: the frozen composite gives {got}, the 09 report has {ch['reproduce']}. Nothing written.")
        return 1
    grid, ratio = band["enter"], band["leave_ratio"]
    table = B.summary(B.phases(composite, baa_lt, target, cfg, grid, ratio, None, end))
    if round(table.at[B.FROZEN, "money_py"]) != got["phase_mean"]:
        print(f"STOP: the study's own frozen rule gives {table.at[B.FROZEN, 'money_py']:.0f}, not {got['phase_mean']}. Nothing written.")
        return 1
    chosen, checks = B.choose(table, band, ch["crisis_floor"])
    monthly = B.first_of_month(composite, baa_lt, target, cfg, grid, ratio, None, end)
    f = table.loc[B.FROZEN]
    if chosen is None:
        verdict = "No threshold qualifies. `NO NEUTRAL ZONE`"
    else:
        c, enter = table.loc[chosen], float(chosen.split()[1])
        verdict = (f"Chosen: `{chosen}`, back to neutral at {enter * ratio:g}. Return to risk {c['ratio']:.2f} against the frozen rule's {f['ratio']:.2f}; "
                   f"money a year {c['money_py']:,.0f} against {f['money_py']:,.0f}; at 0 on {c['neutral']:.0%} of days.")
    out = ["# Neutral zone: evidence", "",
           f"Written by `research/p15_neutral_zone.py dev` at commit `{commit}` on {pd.Timestamp.today():%Y-%m-%d}. Design and the rule that picks a threshold: `{DESIGN}`, fixed before this run.", "",
           f"- Development sample, outcomes to {end.date()}; same snapshot, target, yardstick, hold and timing of record as `research/09_six_month.md`. Nothing from 2020 onward was read.",
           f"- Harness check: the frozen composite gives {got['phase_mean']}bp a year over the phases and {got['first_of_month']}bp on the first-of-month schedule, as in the 09 report.",
           f"- Each band: -1 above +enter, +1 below -enter, back to 0 inside {ratio:g} of the entry threshold; any change of state stands for {cfg['hold']} decision dates.",
           f"- Entry thresholds tried: {', '.join(f'{e:g}' for e in grid)} on the composite (standard deviation {band['composite_sd']} on this sample). All are reported.",
           "- In sample for every factor and sign. Sixth look at this sample.", "",
           "## Verdict", "", verdict, "",
           f"A threshold qualifies when its return to risk is above the frozen rule's in at least {band['phases_min']} of {cfg['phase_step']} phases, it keeps at least "
           f"{ch['crisis_floor']:.0%} of the frozen rule's 2007-2009 money, and it made at least {band['min_calls']} calls. The qualifying threshold with the highest return to risk is chosen.", "",
           checks.map(lambda ok: "yes" if ok else "no").to_markdown(), "",
           "## Mean over the 21 decision-day phases (timing of record)", "", md(table), "",
           "## First-of-month schedule (for information)", "", md(monthly), ""]
    report.write_text("\n".join(out), encoding="utf-8", newline="\n")
    print(md(table))
    print(checks.to_string())
    print(f"{verdict}\nwritten to {band['report']}")
    return 0


def main(argv: list[str]) -> int:
    if argv != ["dev"]:
        sys.exit(__doc__)
    return dev(load_score_config(), load_challenger_config())


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
