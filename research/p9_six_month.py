"""Evidence report for the six-month score. Runs offline from the frozen snapshot and the target store.

Usage: python research/p9_six_month.py dev                    rewrite the development section of research/09_six_month.md
       python research/p9_six_month.py dev --report <file>    write the development section to another file (a rerun check)
       python research/p9_six_month.py second-look            append the 2020-to-latest section; runs once, from committed code
"""
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

from ig_oas.backtest import evidence
from ig_oas.backtest.evaluate import once_only_check
from ig_oas.config import ROOT, load_score_config, load_settings
from ig_oas.data import snapshot, target_store
from ig_oas.data.panel import on_calendar
from ig_oas.models import direction as D

DEV_HEADING = "## Development sample (1997-05 to 2019-12)"
LOOK_HEADING = "## Second look, 2020 to latest (scored once)"


def load_inputs(cfg: dict, end: pd.Timestamp | None) -> tuple[pd.Series, pd.Series, pd.Series, pd.Timestamp]:
    """Composite, BAA_LT and the target on the snapshot panel's calendar, all cut at `end`; and the last target date used."""
    paths = cfg["paths"]
    panel = snapshot.load_panel(ROOT / paths["snapshot_root"], ROOT / paths["snapshot_manifest"]).loc[:end]
    composite = D.run(panel, load_settings(), cfg["composite"])["composite"]
    stored = target_store.read(ROOT / paths["target_store"], cfg["target"]).loc[:panel.index[-1]]
    return composite, panel["BAA_LT"], on_calendar(stored, panel.index), stored.index[-1]


def header(cfg: dict, mode: str, last_target: pd.Timestamp) -> list[str]:
    manifest = json.loads((ROOT / cfg["paths"]["snapshot_manifest"]).read_text(encoding="utf-8"))
    return ["# Six-month IG score: evidence", "",
            f"Written by `research/p9_six_month.py {mode}`. Design: `docs/superpowers/specs/2026-11-13-six-month-score-design.md`.", "",
            f"- Snapshot `{manifest['name']}`, panel sha256 `{manifest['files'][snapshot.PANEL]}`.",
            f"- Target `{cfg['target']}` from the target store, last date used {last_target.date()}, on the panel's trading calendar.",
            f"- Money per unit of tilt in bp of return: carry by calendar days less {cfg['spread_duration']} times the OAS change.",
            f"- Hold {cfg['hold']} decision dates; timing of record: the score takes effect {cfg['delay']} trading day after the decision date.", ""]


def comparison(tables: dict, review: dict) -> str:
    """The repo's zero-delay money a year beside the review's figures (measured on ICE's own observation dates)."""
    repo = {"phase_mean": tables["phases"].groupby("rule")["money_py_d0"].mean(), "first_of_month": tables["headline"]["money_py_d0"]}
    rows = [{"rule": rule, "schedule": schedule.replace("_", " "), "repo": round(repo[schedule][rule]), "review": review[schedule][rule],
             "difference": f"{repo[schedule][rule] / review[schedule][rule] - 1:+.0%}"}
            for schedule in ("phase_mean", "first_of_month") for rule in evidence.RULES]
    return pd.DataFrame(rows).to_markdown(index=False)


def dev(cfg: dict, report: Path | None = None) -> int:
    report = report or ROOT / cfg["paths"]["report"]
    refusal = once_only_check("dev", report, ROOT / cfg["paths"]["report"], LOOK_HEADING)
    if refusal:
        print(refusal)
        return 1
    end = pd.Timestamp(cfg["dev_end"])
    composite, baa_lt, target, last_target = load_inputs(cfg, end)
    tables = evidence.build(composite, baa_lt, target, cfg, None, end)
    ok, lines = evidence.reproduction(tables["phases"], cfg["reproduce"])
    p5 = evidence.call_loss_p5(tables["phase_calls"])
    notes = ["Outcomes end on or before 2019-12-31. Nothing later is loaded.",
             f"5th percentile of the composite's call money, all 21 phases pooled: {p5:.0f}bp (the call-loss tripwire).",
             "Reproduction of the review at zero delay, composite, mean over 21 phases: " + "; ".join(lines) + f". Verdict: {'PASS' if ok else 'STOP'}."]
    md = header(cfg, "dev", last_target) + [evidence.render(tables, DEV_HEADING, notes),
                                           "### Zero-delay money a year beside the review's figures", "",
                                           "The review measured on ICE's own observation dates, which include 216 non-trading days. No pass mark for the comparators.", "",
                                           comparison(tables, cfg["review_figures"]), ""]
    report.write_text("\n".join(md), encoding="utf-8")
    print("\n".join(lines))
    print(f"call loss p5: {p5:.0f}bp")
    print(f"REPRODUCTION: {'PASS' if ok else 'STOP'}")
    print(f"wrote {report}")
    return 0 if ok else 1


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def second_look(cfg: dict) -> int:
    report = ROOT / cfg["paths"]["report"]
    refusal = once_only_check("test", report, report, LOOK_HEADING)
    if refusal or not report.exists():
        print(refusal or "run the dev mode first")
        return 1
    if git("status", "--porcelain", "--untracked-files=no"):
        print("commit the code first: the second look must be tied to a commit")
        return 1
    commit = git("rev-parse", "--short", "HEAD")
    composite, baa_lt, target, last_target = load_inputs(cfg, None)
    start, end = pd.Timestamp(cfg["second_look_start"]), composite.index[-1]
    tables = evidence.build(composite, baa_lt, target, cfg, start, end)
    ok, mean = evidence.second_look_verdict(tables["phases"])
    notes = [f"Scored once, with the code at commit `{commit}`, on {start.date()} to {end.date()} (target used to {last_target.date()}).",
             "Rule fixed in the design before this run: the build stops if the composite's money a year, averaged over the 21 "
             "decision-day phases at the timing of record, is below zero. The comparison with always +1 has no pass mark.",
             "Every path continues from 1997: standing scores, hold clocks and the 21 grids carry over. Only money from "
             f"{start.date()} on is counted.",
             "This sample is small and not clean: v2 was scored on it once at 63 days on the proxy target, the choice of v2's themes "
             "saw its statistics, and it holds about 13 independent six-month windows. It can refute the model. It cannot confirm it.",
             f"Verdict: {'PASS' if ok else 'STOP'}. The composite's money a year averaged over the 21 phases is {mean:.0f}bp."]
    with report.open("a", encoding="utf-8") as f:
        f.write("\n" + evidence.render(tables, LOOK_HEADING, notes))
    head = tables["headline"]
    print(f"window {start.date()} to {end.date()}, code at {commit}")
    print(f"composite, first-of-month schedule: {head.loc['composite', 'money_py']:.0f}bp a year; always +1: {head.loc['always +1', 'money_py']:.0f}bp a year")
    print(f"composite, mean over 21 phases: {mean:.0f}bp a year")
    print(f"SECOND LOOK: {'PASS' if ok else 'STOP'}")
    return 0 if ok else 1


if __name__ == "__main__":
    args = sys.argv[1:]
    if args == ["dev"]:
        sys.exit(dev(load_score_config()))
    if len(args) == 3 and args[:2] == ["dev", "--report"]:
        sys.exit(dev(load_score_config(), Path(args[2]).resolve()))
    if args == ["second-look"]:
        sys.exit(second_look(load_score_config()))
    sys.exit(__doc__)
