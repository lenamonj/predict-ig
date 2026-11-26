"""The one test a candidate block gets against the frozen composite, and the report section it writes.

The rule is in config/bloomberg.yaml (`test:`), fixed before any run: a block is rejected unless its money a year,
averaged over the 21 decision-day phases, is above the frozen composite's over the whole window and outside 2007-2009,
it keeps the stated share of the 2007-2009 money, and its disagreements with the frozen composite are better timed
than the same path displaced in time. Built from series, so it runs in tests on made-up data.
"""
import pandas as pd

from ig_oas.backtest import challenger_eval as E
from ig_oas.backtest import evidence


def harness(composite: pd.Series, baa_lt: pd.Series, target: pd.Series, cfg: dict, end: pd.Timestamp) -> dict:
    """The frozen composite's two headline figures on this data: the mean over the phases and the first-of-month
    schedule, in whole bp a year. They are compared with the committed 344 and 436 before any block is scored."""
    periods = E.phase_periods(composite, baa_lt, target, cfg, None, end)
    tables = evidence.build(composite, baa_lt, target, cfg, None, end)
    return {"phase_mean": round(periods["all"].mean()), "first_of_month": round(tables["headline"].loc["composite", "money_py"])}


def harness_ok(got: dict, committed: dict, tolerance: float) -> bool:
    """Exact on the frozen snapshot (tolerance 0); within the transfer tolerance on a machine's own data."""
    return all(abs(got[k] / committed[k] - 1.0) <= tolerance for k in ("phase_mean", "first_of_month"))


def evaluate(frozen: pd.Series, block: pd.Series, baa_lt: pd.Series, target: pd.Series, cfg: dict, test: dict, end: pd.Timestamp) -> dict:
    """The four conditions, each with what was measured and whether it was met."""
    pf, pb = (E.phase_periods(s, baa_lt, target, cfg, None, end) for s in (frozen, block))
    v = E.verdict(pf, pb, test["crisis_floor"])
    t = E.difference_test(frozen, block, baa_lt, target, cfg, None, end, test["min_shift"])
    checks = [("1. whole window, phase mean above", f"{v['all']:,.0f} against {v['frozen_all']:,.0f}", v["beats_all"]),
              (f"2. difference test, p at or below {test['p_max']}", f"p = {t['p']:.3f}", t["p"] <= test["p_max"]),
              ("3. outside 2007-2009, phase mean above", f"{v['outside']:,.0f} against {v['frozen_outside']:,.0f}", v["beats_outside"]),
              (f"4. 2007-2009, at least {test['crisis_floor']:.0%}",
               f"{v['crisis']:,.0f} against {v['frozen_crisis']:,.0f} ({v['crisis'] / v['frozen_crisis']:.0%})", v["keeps_crisis"])]
    return {"checks": checks, "passed": all(ok for _, _, ok in checks), "difference": t, "phases_above": E.phases_above(pf, pb), "phases": len(pb)}


def section(heading: str, block: dict, result: dict, notes: list[str]) -> list[str]:
    """The report section of one block: what was tested, the verdict table and the difference test. Money, counts and
    p-values only; no value of any input series."""
    rule = pd.DataFrame([{"condition": c, "block against the frozen composite": r, "met": "yes" if ok else "no"} for c, r, ok in result["checks"]])
    d = result["difference"]
    diff = pd.DataFrame([{"money a year against the frozen composite": f"{d['money']:+,.0f}", "displaced paths, mean (sd)": f"{d['null_mean']:+,.0f} ({d['null_sd']:,.0f})",
                          "p": f"{d['p']:.3f}", "shifts": d["shifts"], "decision dates where the score differs": f"{d['share_differ']:.0%}"}])
    factors = "; ".join(f"{f['id']} {f['name']} (theme {f['theme']}, sign {f['sign']:+d}, weight {f['weight']})" for f in block["factors"])
    return ["", heading, "", *[f"- {n}" for n in notes], f"- Factors: {factors}. Nothing fitted.", "",
            "### Verdict", "", rule.to_markdown(index=False, disable_numparse=True), "",
            f"Verdict: `{'PASS' if result['passed'] else 'REJECTED'}`", "",
            "### The difference test", "",
            "Money of the score difference (block less frozen composite), mean over the phases, against the same path displaced in time.", "",
            diff.to_markdown(index=False, disable_numparse=True), "",
            f"The block is above the frozen composite in {result['phases_above']} of {result['phases']} phases (for information).", ""]
