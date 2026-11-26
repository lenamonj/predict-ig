"""Decision schedule study (c5): the frozen composite decided on every trading day with a 63-trading-day hold.
Offline, from committed code:

    python research/p13_schedule.py dev     write research/13_schedule.md (development sample); runs once
    python research/p13_schedule.py look    append 2020 to latest after a pass; runs once
"""
import subprocess
import sys

import pandas as pd

from ig_oas.backtest import challenger_eval as E
from ig_oas.backtest import evidence, money
from ig_oas.config import ROOT, load_challenger_config, load_score_config, load_settings
from ig_oas.data import snapshot, target_store
from ig_oas.data.panel import on_calendar
from ig_oas.models import direction as D

SPEC = "docs/superpowers/specs/2026-11-24-decision-schedule-design.md"
LOOK_HEADING = "## 2020 to latest (one look, not a clean sample)"
DELAYS = (0, 1, 5)


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def md(df: pd.DataFrame, index: bool = True) -> str:
    return df.to_markdown(index=index, disable_numparse=True)


def measure(cfg: dict, ch: dict, start: pd.Timestamp | None, end: pd.Timestamp | None) -> dict:
    """Everything both modes report: the frozen monthly rule over its phases and c5, on the window [start, end]."""
    paths, sch, sd, delay = cfg["paths"], ch["schedule"], cfg["spread_duration"], cfg["delay"]
    panel = snapshot.load_panel(ROOT / paths["snapshot_root"], ROOT / paths["snapshot_manifest"]).loc[:end]
    composite = D.run(panel, load_settings(), cfg["composite"])["composite"]
    target = on_calendar(target_store.read(ROOT / paths["target_store"], cfg["target"]).loc[:panel.index[-1]], panel.index)
    end = end if end is not None else composite.index[-1]
    oas, baa_lt = target.loc[:end], panel["BAA_LT"]

    frozen = evidence.build(composite, baa_lt, target, cfg, start, end)
    periods = E.phase_periods(composite, baa_lt, target, cfg, start, end)
    start = start if start is not None else frozen["calls"]["start"].min()
    score = E.daily_score(composite, baa_lt, oas, cfg, sch["hold_days"])
    daily = {d: money.pnl(score, oas, sd, d) for d in DELAYS}
    calls = money.calls(score, oas, sd, delay, start, end)
    test = E.schedule_test(score, E.phase_scores(composite, baa_lt, oas, cfg), oas, cfg, start, end, sch["min_shift_days"])
    return {"start": start, "end": end, "frozen": frozen, "periods": periods, "calls": calls, "test": test,
            "summary": money.summary(daily[delay], start, end), "sub": evidence._subperiods(daily[delay], start, end),
            "by_delay": {d: evidence._money_py(daily[d], start, end) for d in DELAYS}, "changes": money.changes_per_year(score, start, end)}


def comparison(m: dict) -> pd.DataFrame:
    """One row per schedule: the monthly rule as its phase mean and on the first of the month, and c5."""
    ph = m["frozen"]["phases"]
    ph = ph[ph["rule"] == "composite"]
    head, calls = m["frozen"]["headline"].loc["composite"], m["calls"]
    rows = {"monthly, mean of the 21 phases": {"money a year": ph["money_py"].mean(), "return to risk": ph["ratio"].mean(), "worst drawdown": ph["max_dd"].mean(),
                                               "changes a year": ph["changes_py"].mean(), "calls": ph["n_calls"].mean(), "calls that made money": ph["calls_made_money"].mean()},
            "monthly, first of month": {"money a year": head["money_py"], "return to risk": head["ratio"], "worst drawdown": head["max_dd"],
                                        "changes a year": head["changes_py"], "calls": head["n_calls"], "calls that made money": head["calls_made_money"]},
            "c5, every trading day": {"money a year": m["summary"]["money_py"], "return to risk": m["summary"]["ratio"], "worst drawdown": m["summary"]["max_dd"],
                                      "changes a year": m["changes"], "calls": len(calls), "calls that made money": float((calls["money"] > 0).mean())}}
    t = pd.DataFrame(rows).T
    return pd.DataFrame({"money a year": t["money a year"].map("{:,.0f}".format), "return to risk": t["return to risk"].map("{:.2f}".format),
                         "worst drawdown": t["worst drawdown"].map("{:,.0f}".format), "changes a year": t["changes a year"].map("{:.2f}".format),
                         "calls": t["calls"].map("{:.0f}".format), "calls that made money": t["calls that made money"].map("{:.0%}".format)})


def body(m: dict, ch: dict) -> list[str]:
    t, sub = m["test"], m["sub"]
    first = m["frozen"]["subperiods"].loc["composite"]
    periods = pd.DataFrame({"monthly, first of month": first, "c5, every trading day": pd.Series(sub)}).T.map(lambda v: f"{v:,.0f}")
    delays = pd.DataFrame({"c5, every trading day": {f"delay {d}": f"{v:,.0f}" for d, v in m["by_delay"].items()}}).T
    test = pd.DataFrame([{"money a year against the phase mean": f"{t['money']:+,.0f}", "displaced paths, mean (sd)": f"{t['null_mean']:+,.0f} ({t['null_sd']:,.0f})",
                          "p": f"{t['p']:.3f}", "shifts": t["shifts"], "days on which the positions differ": f"{t['share_differ']:.0%}"}])
    return ["### The schedules side by side (timing of record)", "", md(comparison(m)), "",
            "### Position difference test", "",
            f"Position of c5 less the position of each monthly phase, against the same daily path displaced by {ch['schedule']['min_shift_days']} trading days or more.", "",
            md(test, index=False), "",
            "### Money a year by sub-period", "", md(periods), "",
            "### c5 at other delays between the decision and the position (trading days)", "", md(delays), "",
            "### Calls of c5 (timing of record)", "", evidence._table(m["calls"], index=False), ""]


def dev(cfg: dict, ch: dict) -> int:
    sch, report = ch["schedule"], ROOT / ch["schedule"]["report"]
    if report.exists() or git("status", "--porcelain", "--untracked-files=no"):
        print("the report exists already, or tracked files are uncommitted")
        return 1
    commit, end = git("rev-parse", "--short", "HEAD"), pd.Timestamp(cfg["dev_end"])
    m = measure(cfg, ch, None, end)
    per = m["periods"][E.MEASURES].mean()
    got = {"phase_mean": round(per["all"]), "first_of_month": round(m["frozen"]["headline"].loc["composite", "money_py"])}
    if got != ch["reproduce"]:
        print(f"STOP: the frozen rule gives {got}, the 09 report has {ch['reproduce']}. Nothing written.")
        return 1

    mine = {"all": m["summary"]["money_py"], "outside": m["sub"]["outside 2007-2009"], "crisis": m["sub"]["2007-2009"]}
    checks = [("1. whole window, above the phase mean", f"{mine['all']:,.0f} against {per['all']:,.0f}", mine["all"] > per["all"]),
              (f"2. position difference test, p at or below {sch['p_max']}", f"p = {m['test']['p']:.3f}", m["test"]["p"] <= sch["p_max"]),
              ("3. outside 2007-2009, above the phase mean", f"{mine['outside']:,.0f} against {per['outside']:,.0f}", mine["outside"] > per["outside"]),
              (f"4. 2007-2009, at least {ch['crisis_floor']:.0%} of the phase mean", f"{mine['crisis']:,.0f} against {per['crisis']:,.0f} ({mine['crisis'] / per['crisis']:.0%})",
               mine["crisis"] >= ch["crisis_floor"] * per["crisis"])]
    passed = all(ok for _, _, ok in checks)
    rule = pd.DataFrame([{"condition": c, "c5 against the monthly rule": r, "met": "yes" if ok else "no"} for c, r, ok in checks])
    finding = (f"Changes a year: {m['changes']:.2f}, above {sch['changes_finding']}: a finding against the rule." if m["changes"] > sch["changes_finding"]
               else f"Changes a year: {m['changes']:.2f} (at or below {sch['changes_finding']}; the monthly rule makes 1.96).")
    text = ["# Decision schedule (c5): evidence", "",
            f"Written by `research/p13_schedule.py dev` at commit `{commit}`. Design and rejection rule: `{SPEC}`, fixed before this run.", "",
            f"- Development sample {m['start'].date()} to {end.date()}, same snapshot, target, yardstick and timing of record as `research/09_six_month.md`. "
            f"Harness check: the frozen rule gives {got['phase_mean']}bp a year over the phases and {got['first_of_month']}bp on the first-of-month schedule, as in the 09 report.",
            f"- c5: the frozen composite decided on every trading day; a score must stand {sch['hold_days']} trading days. Nothing else changes.",
            "- The benchmark is the monthly rule's mean over its 21 decision-day phases. The first-of-month schedule is one favorable draw from that range.",
            "- Fifth challenger scored on this sample on 2026-11-24. Index spreads are evaluated prices: part of any gain from acting sooner may not be tradable.", "",
            "## Verdict", "", md(rule, index=False), "", f"Verdict: `{'PASS' if passed else 'REJECTED'}`", "", finding, "",
            "## Development sample", "", *body(m, ch)]
    report.write_text("\n".join(text), encoding="utf-8")
    print(rule.to_string(index=False))
    print(comparison(m).to_string())
    print(finding)
    print(f"verdict: {'PASS' if passed else 'REJECTED'}\nwrote {report.relative_to(ROOT)}")
    return 0


def look(cfg: dict, ch: dict) -> int:
    report = ROOT / ch["schedule"]["report"]
    text = report.read_text(encoding="utf-8") if report.exists() else ""
    if "Verdict: `PASS`" not in text or LOOK_HEADING in text or git("status", "--porcelain", "--untracked-files=no"):
        print("c5 did not pass, the look has been taken, or tracked files are uncommitted")
        return 1
    commit, start = git("rev-parse", "--short", "HEAD"), pd.Timestamp(cfg["second_look_start"])
    m = measure(cfg, ch, start, None)
    mine, frozen = m["summary"]["money_py"], m["periods"]["all"].mean()
    finding = "below zero" if mine < 0 else "below the monthly rule's phase mean" if mine < frozen else "above the monthly rule's phase mean"
    out = ["", LOOK_HEADING, "",
           f"- Taken once, at commit `{commit}`, on {start.date()} to {m['end'].date()}. Paths continue from 1997; only money from {start.date()} is counted.",
           "- Not a clean sample: the frozen rule's calls here were known when c5 was defined. No pass mark.",
           f"- c5: {mine:,.0f}bp a year against {frozen:,.0f} for the monthly rule's phase mean; position difference test p = {m['test']['p']:.3f}; "
           f"{m['changes']:.2f} changes a year. Finding: {finding}.", "", *body(m, ch)]
    with report.open("a", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"c5: {mine:,.0f}bp a year; monthly phase mean: {frozen:,.0f}; p = {m['test']['p']:.3f}; changes a year {m['changes']:.2f}; {finding}")
    return 0


if __name__ == "__main__":
    modes = {"dev": dev, "look": look}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        sys.exit(__doc__)
    sys.exit(modes[sys.argv[1]](load_score_config(), load_challenger_config()))
