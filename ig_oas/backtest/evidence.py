"""Evidence tables for the six-month score, built from series so they run offline and in tests.

Every path (scores and the decision-day grids) starts at the first decision date on which the target's trend exists
and runs to `end`. Only the money earned from `count_from` on is counted, so a later window never restarts a path.
"""
import numpy as np
import pandas as pd

from ig_oas.backtest import money
from ig_oas.models import crosscheck, score

RULES = ["composite", "always +1", "valuation", "trend", "gate"]
PERIODS = [("1997-2006", "1997-01-01", "2006-12-31"), ("2007-2009", "2007-01-01", "2009-12-31"),
           ("2010-2019", "2010-01-01", "2019-12-31"), ("2020 on", "2020-01-01", "2262-01-01")]
CRISIS = (pd.Timestamp("2007-01-01"), pd.Timestamp("2009-12-31"))
CALLS_HEADING = "### The composite's calls (first-of-month schedule, timing of record)"


def _scores(composite: pd.Series, baa_lt: pd.Series, target: pd.Series, dates: pd.DatetimeIndex, cfg: dict) -> dict[str, pd.Series]:
    """Score of every rule on the dates where the comparators' features exist, so all rules share one start."""
    comp = crosscheck.comparators(baa_lt, target, dates, cfg["hold"], cfg["trend_window"])
    return {"composite": score.score_on(composite, comp["always +1"].index, cfg["hold"]), **comp}


def _money_py(daily: pd.Series, a: pd.Timestamp, b: pd.Timestamp) -> float:
    return float(daily.loc[a:b].sum() / ((b - a).days / 365.25))


def _subperiods(daily: pd.Series, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    """Money a year in each calendar block that overlaps the window, and outside the crisis years when they are in it."""
    out = {}
    for name, a, b in PERIODS:
        a, b = max(pd.Timestamp(a), start), min(pd.Timestamp(b), end)
        if a < b:
            out[name] = _money_py(daily, a, b)
    if "2007-2009" in out:
        a, b = max(CRISIS[0], start), min(CRISIS[1], end)
        years = ((end - start).days - (b - a).days) / 365.25
        out["outside 2007-2009"] = float((daily.loc[start:end].sum() - daily.loc[a:b].sum()) / years)
    order = [name for name, _, _ in PERIODS[:3]] + ["outside 2007-2009", "2020 on"]
    return {name: out[name] for name in order if name in out}


def build(composite: pd.Series, baa_lt: pd.Series, target: pd.Series, cfg: dict, count_from: pd.Timestamp | None,
          end: pd.Timestamp) -> dict[str, pd.DataFrame]:
    sd, delay, step = cfg["spread_duration"], cfg["delay"], cfg["phase_step"]
    oas = target.loc[:end]
    index = oas.index
    by_month = _scores(composite, baa_lt, oas, score.decision_dates(index), cfg)
    start = count_from if count_from is not None else by_month["composite"].index[0]

    head, sub = {}, {}
    for rule in RULES:
        sc = by_month[rule]
        daily = {d: money.pnl(sc, oas, sd, d) for d in (delay, 0, 5)}
        c = money.calls(sc, oas, sd, delay, start, end)
        ref = money.displaced(sc, oas, sd, delay, start, end)
        head[rule] = {**money.summary(daily[delay], start, end), "money_py_d0": _money_py(daily[0], start, end),
                      "money_py_d5": _money_py(daily[5], start, end), "changes_py": money.changes_per_year(sc, start, end),
                      "n_calls": len(c), "calls_made_money": float((c["money"] > 0).mean()) if len(c) else np.nan,
                      "mean_call": float(c["money"].mean()) if len(c) else np.nan,
                      "worst_call": float(c["money"].min()) if len(c) else np.nan,
                      "best_call": float(c["money"].max()) if len(c) else np.nan,
                      "displaced_mean_py": ref["mean_py"], "displaced_sd_py": ref["sd_py"], "displaced_share": ref["share_at_or_above"]}
        sub[rule] = _subperiods(daily[delay], start, end)

    first = crosscheck.trend(oas.dropna(), cfg["trend_window"]).first_valid_index()
    cache: dict[pd.Timestamp, dict[str, pd.Series]] = {}

    def rule_fn(rule: str):
        def scores(dates: pd.DatetimeIndex) -> pd.Series:
            if dates[0] not in cache:                                          # one grid is scored once and serves every rule
                cache[dates[0]] = _scores(composite, baa_lt, oas, dates, cfg)
            return cache[dates[0]][rule]
        return scores

    phases = []
    for rule in RULES:
        rec = money.across_phases(rule_fn(rule), index, first, step, oas, sd, delay, start, end)
        zero = money.across_phases(rule_fn(rule), index, first, step, oas, sd, 0, start, end)
        rec[["money_py_d0", "ratio_d0", "max_dd_d0"]] = zero[["money_py", "ratio", "max_dd"]].to_numpy()
        phases.append(rec.assign(rule=rule))
    phase_calls = pd.concat([money.calls(scores["composite"], oas, sd, delay, start, end).assign(offset=o)
                             for o, scores in enumerate(cache.values())], ignore_index=True)
    cols = ["rule", "offset", "money_py", "ratio", "max_dd", "money_py_d0", "ratio_d0", "max_dd_d0", "changes_py", "n_calls",
            "calls_made_money", "worst_call"]
    return {"headline": pd.DataFrame.from_dict(head, orient="index").loc[RULES],
            "phases": pd.concat(phases, ignore_index=True)[cols],
            "subperiods": pd.DataFrame.from_dict(sub, orient="index").loc[RULES],
            "calls": money.calls(by_month["composite"], oas, sd, delay, start, end),
            "phase_calls": phase_calls}


def reproduction(phases: pd.DataFrame, expected: dict) -> tuple[bool, list[str]]:
    """The composite's three headline figures at zero delay, averaged over the phases, against the review's."""
    c = phases[phases["rule"] == "composite"]
    checks = [("money a year", c["money_py_d0"].mean(), expected["money_py"]),
              ("return to risk", c["ratio_d0"].mean(), expected["ratio"]),
              ("mean worst drawdown", c["max_dd_d0"].mean(), expected["mean_worst_drawdown"])]
    ok, lines = True, []
    for name, got, ref in checks:
        diff = got / ref - 1.0
        ok = ok and abs(diff) <= expected["tolerance"]
        lines.append(f"{name}: got {got:.2f}, review {ref}, difference {diff:+.0%}")
    return ok, lines


def second_look_verdict(phases: pd.DataFrame) -> tuple[bool, float]:
    """Passes when the composite's money a year, averaged over the phases at the timing of record, is not below zero."""
    mean = float(phases.loc[phases["rule"] == "composite", "money_py"].mean())
    return mean >= 0, mean


def call_loss_p5(phase_calls: pd.DataFrame) -> float:
    return float(np.percentile(phase_calls["money"], 5))


LABELS = {"money_py": "money a year", "ratio": "return to risk", "max_dd": "worst drawdown", "money_py_d0": "money a year, delay 0",
          "money_py_d5": "money a year, delay 5", "ratio_d0": "return to risk, delay 0", "max_dd_d0": "worst drawdown, delay 0",
          "changes_py": "changes a year", "n_calls": "calls", "calls_made_money": "calls that made money", "mean_call": "mean call",
          "worst_call": "worst call", "best_call": "best call", "displaced_mean_py": "displaced signal, mean",
          "displaced_sd_py": "displaced signal, sd", "displaced_share": "displaced at or above", "money": "money",
          "oas_change_bp": "OAS change, bp", "right": "direction right"}


def _cell(col: str, v) -> str:
    if isinstance(v, str):
        return v
    if isinstance(v, (bool, np.bool_)):
        return "yes" if v else "no"
    if pd.isna(v):
        return ""
    if isinstance(v, pd.Timestamp):
        return f"{v:%Y-%m-%d}"
    if "ratio" in col or col in ("months", "changes_py"):
        return f"{v:.2f}"
    if "share" in col or col == "calls_made_money":
        return f"{v:.0%}"
    return f"{v:,.0f}"


def _table(df: pd.DataFrame, index: bool = True) -> str:
    """Markdown with our own number formats (tabulate must not re-parse them)."""
    out = pd.DataFrame({LABELS.get(col, col): [_cell(col, v) for v in df[col]] for col in df.columns}, index=df.index)
    return out.to_markdown(index=index, disable_numparse=True)


def _phase_ranges(phases: pd.DataFrame) -> pd.DataFrame:
    """One row per rule: mean (minimum to maximum) over the decision-day phases."""
    grouped = phases.groupby("rule", sort=False)
    cols = ("money_py", "ratio", "max_dd", "money_py_d0", "ratio_d0", "max_dd_d0", "changes_py", "worst_call")
    return pd.DataFrame({LABELS[col]: [f"{_cell(col, g[col].mean())} ({_cell(col, g[col].min())} to {_cell(col, g[col].max())})"
                                       for _, g in grouped] for col in cols}, index=[rule for rule, _ in grouped])


def render(tables: dict, heading: str, notes: list[str]) -> str:
    """Markdown for one section of the report: money in whole bp, ratios to two decimals."""
    md = [heading, ""] + [f"- {n}" for n in notes] + [
        "", "### First-of-month schedule", "",
        "Money is bp of return a year per unit of tilt. Columns without a delay use the timing of record. "
        "Displaced signal: the same score path shifted in time by 12 months or more; the last column is the share of shifts that made at least as much.", "",
        _table(tables["headline"]), "", "### Money a year by sub-period (timing of record)", "", _table(tables["subperiods"]), "",
        "### Across the 21 decision-day phases: mean (minimum to maximum)", "", _phase_ranges(tables["phases"]).to_markdown(disable_numparse=True), "",
        CALLS_HEADING, "",
        "Money in bp of return per unit of tilt over the life of the call.", "", _table(tables["calls"], index=False), ""]
    return "\n".join(md)


def committed_calls(report: str) -> pd.Series:
    """Score by call start date, read back from every calls table that `render` wrote into a report."""
    calls = {}
    for section in report.split(CALLS_HEADING)[1:]:
        for line in section.split("\n#")[0].splitlines():                      # the table ends at the next heading
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 3 and cells[0][:4].isdigit():
                calls[pd.Timestamp(cells[0])] = int(cells[2])
    return pd.Series(calls, dtype=int).sort_index()
