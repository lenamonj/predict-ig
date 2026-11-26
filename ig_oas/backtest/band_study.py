"""The neutral-zone study: the frozen rule beside the same rule with a neutral zone at each entry threshold of a fixed
grid, on the yardstick and the decision-day phases of the evidence. Design and the rule that picks a threshold:
docs/model/neutral_zone_design.md, fixed before any run. Built from series, so it runs in tests on made-up data.
"""
import numpy as np
import pandas as pd

from ig_oas.backtest import challenger_eval as E
from ig_oas.backtest import evidence, money
from ig_oas.models import crosscheck, score

FROZEN = "frozen rule"
MEASURES = ["money_py", "ratio", "max_dd", "crisis", "outside", "neutral", "changes_py", "n_calls", "calls_made_money"]


def label(enter: float) -> str:
    return f"enter {enter:.2f}"


def rules(composite: pd.Series, grid: list[float], leave_ratio: float, hold: int) -> dict:
    """{name: function of the decision dates giving that rule's score path}: the frozen rule and one band per threshold."""
    out = {FROZEN: lambda dates: score.score_on(composite, dates, hold)}
    for enter in grid:
        out[label(enter)] = lambda dates, e=enter: score.band_score_on(composite, dates, hold, e, e * leave_ratio)
    return out


def _measure(sc: pd.Series, oas: pd.Series, unit: pd.Series, cfg: dict, start: pd.Timestamp, end: pd.Timestamp) -> dict:
    daily = money._pnl(sc, unit, cfg["delay"])
    sub = evidence._subperiods(daily, start, end)
    calls = money.calls(sc, oas, cfg["spread_duration"], cfg["delay"], start, end)
    position = money.held(sc, oas.index, cfg["delay"]).loc[start:end]
    return {**money.summary(daily, start, end), "crisis": sub.get("2007-2009", np.nan), "outside": sub.get("outside 2007-2009", np.nan),
            "neutral": float((position == 0).mean()), "changes_py": money.changes_per_year(sc, start, end), "n_calls": len(calls),
            "calls_made_money": float((calls["money"] > 0).mean()) if len(calls) else np.nan}


def phases(composite: pd.Series, baa_lt: pd.Series | None, target: pd.Series, cfg: dict, grid: list[float], leave_ratio: float,
           start: pd.Timestamp | None, end: pd.Timestamp) -> pd.DataFrame:
    """One row per rule and decision-day phase, at the timing of record, on the grids and from the start of the
    evidence tables: money a year, return to risk, worst drawdown, money in and outside 2007-2009, share of days at
    0, changes a year, calls and the share of calls that made money.

    Without `baa_lt` (the notebook, which has no comparators to line up with) every grid is used as it is and `start`
    must be given."""
    oas = target.loc[:end]
    unit = money.unit_pnl(oas, cfg["spread_duration"])
    if start is None:
        if baa_lt is None:
            raise ValueError("without baa_lt a start date is needed")
        start = E._first_start(composite, baa_lt, oas, cfg)
    first = crosscheck.trend(oas.dropna(), cfg["trend_window"]).first_valid_index()
    fns, rows = rules(composite, grid, leave_ratio, cfg["hold"]), []
    for offset in range(cfg["phase_step"]):
        dates = score.phase_dates(oas.index, first, cfg["phase_step"], offset)
        if baa_lt is not None:                                                # the start every rule of the evidence tables shares
            dates = crosscheck.comparators(baa_lt, oas, dates, cfg["hold"], cfg["trend_window"])["always +1"].index
        for name, fn in fns.items():
            rows.append({"rule": name, "offset": offset, **_measure(fn(dates), oas, unit, cfg, start, end)})
    return pd.DataFrame(rows)


def first_of_month(composite: pd.Series, baa_lt: pd.Series, target: pd.Series, cfg: dict, grid: list[float], leave_ratio: float,
                   start: pd.Timestamp | None, end: pd.Timestamp) -> pd.DataFrame:
    """The same measures on the schedule of record alone (the first trading day of each month). One row per rule."""
    oas = target.loc[:end]
    unit = money.unit_pnl(oas, cfg["spread_duration"])
    if start is None:
        start = E._first_start(composite, baa_lt, oas, cfg)
    dates = crosscheck.comparators(baa_lt, oas, score.decision_dates(oas.index), cfg["hold"], cfg["trend_window"])["always +1"].index
    return pd.DataFrame({name: _measure(fn(dates), oas, unit, cfg, start, end) for name, fn in rules(composite, grid, leave_ratio, cfg["hold"]).items()}).T


def summary(ph: pd.DataFrame) -> pd.DataFrame:
    """Mean over the phases of every measure, and for each band the number of phases in which its return to risk and
    its money are above the frozen rule's. One row per rule, the frozen rule first."""
    order = list(dict.fromkeys(ph["rule"]))
    mean = ph.groupby("rule")[MEASURES].mean().loc[order]
    wide = {m: ph.pivot(index="offset", columns="rule", values=m) for m in ("ratio", "money_py")}
    mean["ratio_above"] = [np.nan if r == FROZEN else int((wide["ratio"][r] > wide["ratio"][FROZEN]).sum()) for r in order]
    mean["money_above"] = [np.nan if r == FROZEN else int((wide["money_py"][r] > wide["money_py"][FROZEN]).sum()) for r in order]
    return mean


def choose(table: pd.DataFrame, band: dict, crisis_floor: float) -> tuple[str | None, pd.DataFrame]:
    """The rule of the design: a band qualifies when its return to risk is above the frozen rule's in at least
    `phases_min` phases, it keeps at least `crisis_floor` of the frozen rule's 2007-2009 money, and it made at least
    `min_calls` calls. The qualifying band with the highest return to risk is chosen; none qualifying means no band.
    Returns the chosen rule's name (or None) and one row of conditions per band."""
    f, rows = table.loc[FROZEN], {}
    for name, r in table.drop(index=FROZEN).iterrows():
        rows[name] = {"return to risk above in enough phases": bool(r["ratio_above"] >= band["phases_min"]),
                      "keeps the 2007-2009 money": bool(r["crisis"] >= crisis_floor * f["crisis"]),
                      "enough calls": bool(r["n_calls"] >= band["min_calls"])}
    checks = pd.DataFrame.from_dict(rows, orient="index")
    checks["qualifies"] = checks.all(axis=1)
    ok = table.loc[checks.index[checks["qualifies"]], "ratio"]
    return (str(ok.idxmax()) if len(ok) else None), checks
