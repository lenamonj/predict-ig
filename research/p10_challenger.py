"""Three-month challenger study. Runs offline from the frozen snapshot and the target store, from committed code.

Usage: python research/p10_challenger.py dev     write research/10_challenger.md (development sample); runs once
       python research/p10_challenger.py look    append 2020 to latest for the carried challenger; runs once
"""
import re
import subprocess
import sys

import pandas as pd

from ig_oas.backtest import challenger_eval as E
from ig_oas.backtest import evidence
from ig_oas.config import ROOT, load_challenger_config, load_score_config, load_settings
from ig_oas.data import snapshot, target_store
from ig_oas.data.panel import on_calendar
from ig_oas.models import challenger
from ig_oas.models import direction as D
from ig_oas.models.score import decision_dates

SPEC = "docs/superpowers/specs/2026-11-24-three-month-challenger-design.md"
LOOK_HEADING = "## 2020 to latest (one look, not a clean sample)"
NAMES = {"composite": "frozen composite", "c1": "c1 one-sided valuation", "c2": "c2 fitted weights"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def load_inputs(cfg: dict, ch: dict, end: pd.Timestamp | None) -> tuple[dict, pd.DataFrame, pd.Series, pd.Series]:
    """The three composites, the weights of c2, BAA_LT and the target on the snapshot calendar, all cut at `end`."""
    paths = cfg["paths"]
    panel = snapshot.load_panel(ROOT / paths["snapshot_root"], ROOT / paths["snapshot_manifest"]).loc[:end]
    res = D.run(panel, load_settings(), cfg["composite"])
    target = on_calendar(target_store.read(ROOT / paths["target_store"], cfg["target"]).loc[:panel.index[-1]], panel.index)
    built = challenger.build(res["theme_z"], res["library"]["themes"], target, ch)
    return {"composite": res["composite"], "c1": built["c1"], "c2": built["c2"]}, built["weights"], panel["BAA_LT"], target


def measure(series: dict, baa_lt: pd.Series, target: pd.Series, cfg: dict, start: pd.Timestamp | None, end: pd.Timestamp) -> tuple[dict, dict]:
    tables = {k: evidence.build(s, baa_lt, target, cfg, start, end) for k, s in series.items()}
    periods = {k: E.phase_periods(s, baa_lt, target, cfg, start, end) for k, s in series.items()}
    return tables, periods


def stacked(tables: dict, part: str) -> pd.DataFrame:
    """One row per model from each model's own table, with always +1 from the frozen composite's."""
    rows = {}
    for k, t in tables.items():
        rows[NAMES[k]] = t[part].loc["composite"]
        if k == "composite":
            rows["always +1"] = t[part].loc["always +1"]
    return pd.DataFrame(rows).T


def phase_ranges(tables: dict) -> str:
    first = next(iter(tables.values()))["phases"]
    parts = [t["phases"][t["phases"]["rule"] == "composite"].assign(rule=NAMES[k]) for k, t in tables.items()]
    parts.insert(1, first[first["rule"] == "always +1"])
    return evidence._phase_ranges(pd.concat(parts, ignore_index=True)).to_markdown(disable_numparse=True)


def period_means(periods: dict) -> str:
    rows = {NAMES[k]: p[E.MEASURES].mean() for k, p in periods.items()}
    out = pd.DataFrame(rows).T.rename(columns={"all": "whole window", "outside": "outside 2007-2009", "crisis": "2007-2009"})
    return out.dropna(axis=1).map(lambda v: f"{v:,.0f}").to_markdown(disable_numparse=True)


def tables_md(tables: dict, periods: dict) -> list[str]:
    md = ["### Money a year, mean over the 21 decision-day phases (timing of record)", "", period_means(periods), "",
          "### First-of-month schedule", "", evidence._table(stacked(tables, "headline")), "",
          "### Money a year by sub-period, first-of-month schedule", "", evidence._table(stacked(tables, "subperiods")), "",
          "### Across the 21 decision-day phases: mean (minimum to maximum)", "", phase_ranges(tables), ""]
    for k in [k for k in tables if k != "composite"]:
        md += [f"### Calls of {NAMES[k]} (first-of-month schedule, timing of record)", "", evidence._table(tables[k]["calls"], index=False), ""]
    return md


def dev(cfg: dict, ch: dict) -> int:
    report = ROOT / ch["report"]
    if report.exists():
        print(f"{report.name} exists; the development run is made once")
        return 1
    if git("status", "--porcelain", "--untracked-files=no"):
        print("commit the code first: the run must be tied to a commit")
        return 1
    commit, end = git("rev-parse", "--short", "HEAD"), pd.Timestamp(cfg["dev_end"])
    series, weights, baa_lt, target = load_inputs(cfg, ch, end)
    tables, periods = measure(series, baa_lt, target, cfg, None, end)

    got = {"phase_mean": round(periods["composite"]["all"].mean()), "first_of_month": round(tables["composite"]["headline"].loc["composite", "money_py"])}
    if got != ch["reproduce"]:
        print(f"STOP: the frozen composite gives {got}, the 09 report has {ch['reproduce']}. Nothing written.")
        return 1

    v = {k: E.verdict(periods["composite"], periods[k], ch["crisis_floor"]) for k in ("c1", "c2")}
    keep = E.carried(v["c1"], v["c2"])
    rule = pd.DataFrame({NAMES[k]: {"whole window": f"{x['all']:,.0f} against {x['frozen_all']:,.0f}", "above": x["beats_all"],
                                    "outside 2007-2009": f"{x['outside']:,.0f} against {x['frozen_outside']:,.0f}", "above ": x["beats_outside"],
                                    "2007-2009": f"{x['crisis']:,.0f} against {x['frozen_crisis']:,.0f} ({x['crisis'] / x['frozen_crisis']:.0%})",
                                    f"at least {ch['crisis_floor']:.0%}": x["keeps_crisis"], "verdict": "PASS" if x["passed"] else "REJECTED"}
                         for k, x in v.items()}).T.replace({True: "yes", False: "no"})

    start = tables["composite"]["calls"]["start"].min()
    dates = decision_dates(target.index)
    dates = dates[dates >= start]
    stats = pd.DataFrame({NAMES[k]: E.direction_stats(s, target, ch["horizon"], dates) for k, s in series.items()}).T
    stats = pd.DataFrame({"months": stats["n"].map("{:.0f}".format), "direction right": stats["hit"].map("{:.1%}".format),
                          "share followed by wider": stats["base_wider"].map("{:.1%}".format), "rank IC": stats["ic"].map("{:+.2f}".format)})
    fitted = weights[(weights.sub(weights.mean(axis=1), axis=0).abs() > 1e-12).any(axis=1)]

    md = ["# Three-month challenger: evidence", "",
          f"Written by `research/p10_challenger.py dev` at commit `{commit}`. Design and rejection rule: `{SPEC}`, fixed before this run.", "",
          f"- Development sample, outcomes to {end.date()}, same snapshot, target, yardstick, hold and timing of record as `research/09_six_month.md`.",
          f"- Harness check: the frozen composite gives {got['phase_mean']}bp a year over the phases and {got['first_of_month']}bp on the first-of-month schedule, as in the 09 report.",
          "- c1: the frozen composite with the valuation theme counted only when cheap (its reading capped at zero). Nothing fitted.",
          f"- c2: the theme readings of c1 with fitted weights: no-intercept logistic on the {ch['horizon']}-day direction of the target, coefficients at or above zero, "
          f"refit each January on completed outcomes (at least {ch['min_obs']}), averaged {ch['shrink']:.0%} with equal weights.",
          "- This sample is in sample for every factor and sign. A pass here shows a documented defect is addressed; it does not prove a better model.", "",
          "## Verdict", "", "Money a year, mean over the 21 decision-day phases, challenger against the frozen composite.", "",
          rule.to_markdown(disable_numparse=True), "", f"Carried challenger: `{keep or 'none'}`", "",
          "## Development sample (1997-05 to 2019-12)", "", *tables_md(tables, periods),
          f"### Direction at {ch['horizon']} trading days, first-of-month raw calls with no hold (for information)", "",
          "Rank IC is the composite against the change that followed: positive means a high reading was followed by wider spreads.", "",
          stats.to_markdown(disable_numparse=True), "",
          "### Weights of c2 at each refit (equal weights before the first fit)", "",
          fitted.rename(index=lambda d: f"{d:%Y-%m-%d}").map("{:.2f}".format).to_markdown(disable_numparse=True), ""]
    report.write_text("\n".join(md), encoding="utf-8")
    print(rule.to_string())
    print(f"carried: {keep or 'none'}\nwrote {report.relative_to(ROOT)}")
    return 0


def look(cfg: dict, ch: dict) -> int:
    report = ROOT / ch["report"]
    text = report.read_text(encoding="utf-8") if report.exists() else ""
    keep = re.search(r"Carried challenger: `(c1|c2)`", text)
    if not keep or LOOK_HEADING in text:
        print("no carried challenger in the report, or the look has already been taken")
        return 1
    if git("status", "--porcelain", "--untracked-files=no"):
        print("commit the code and the report first: the look must be tied to a commit")
        return 1
    commit, keep = git("rev-parse", "--short", "HEAD"), keep.group(1)
    series, _, baa_lt, target = load_inputs(cfg, ch, None)
    series = {k: series[k] for k in ("composite", keep)}
    start, end = pd.Timestamp(cfg["second_look_start"]), series["composite"].index[-1]
    tables, periods = measure(series, baa_lt, target, cfg, start, end)
    mine, frozen = periods[keep]["all"].mean(), periods["composite"]["all"].mean()
    finding = ("below zero" if mine < 0 else "below the frozen composite" if mine < frozen else "above the frozen composite")
    md = ["", LOOK_HEADING, "",
          f"- Taken once, at commit `{commit}`, on {start.date()} to {end.date()}. Paths continue from 1997; only money from {start.date()} is counted.",
          "- Not a clean sample: the frozen composite was already scored here and its calls were known when the challengers were designed. No pass mark.",
          f"- {NAMES[keep]}: {mine:,.0f}bp a year over the 21 phases against {frozen:,.0f} for the frozen composite. Finding: {finding}.", "",
          *tables_md(tables, periods)]
    with report.open("a", encoding="utf-8") as f:
        f.write("\n".join(md))
    print(f"{NAMES[keep]}: {mine:,.0f}bp a year; frozen composite: {frozen:,.0f}bp a year; {finding}")
    return 0


if __name__ == "__main__":
    modes = {"dev": dev, "look": look}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        sys.exit(__doc__)
    sys.exit(modes[sys.argv[1]](load_score_config(), load_challenger_config()))
