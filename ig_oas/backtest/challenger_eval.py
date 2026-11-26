"""Evaluation of a challenger against the frozen composite: per-phase money by sub-period, direction statistics and
the rejection rule stated in research/10_challenger.md."""
import numpy as np
import pandas as pd

from ig_oas.backtest import evidence, money
from ig_oas.models import crosscheck, score

MEASURES = ["all", "outside", "crisis"]


def _first_start(composite: pd.Series, baa_lt: pd.Series, oas: pd.Series, cfg: dict) -> pd.Timestamp:
    """The default start of every table: the first first-of-month decision date with a score."""
    return evidence._scores(composite, baa_lt, oas, score.decision_dates(oas.index), cfg)["composite"].index[0]


def phase_scores(composite: pd.Series, baa_lt: pd.Series, oas: pd.Series, cfg: dict) -> list[pd.Series]:
    """The composite's score path on each decision-day phase, on the same grids as evidence.build."""
    first = crosscheck.trend(oas.dropna(), cfg["trend_window"]).first_valid_index()
    return [evidence._scores(composite, baa_lt, oas, score.phase_dates(oas.index, first, cfg["phase_step"], offset), cfg)["composite"]
            for offset in range(cfg["phase_step"])]


def phase_periods(composite: pd.Series, baa_lt: pd.Series, target: pd.Series, cfg: dict, start: pd.Timestamp | None,
                  end: pd.Timestamp) -> pd.DataFrame:
    """Money a year at the timing of record for each decision-day phase: the whole window, 2007-2009 and outside
    2007-2009 (missing when the window does not hold those years). Same grids and start as evidence.build."""
    oas = target.loc[:end]
    unit = money.unit_pnl(oas, cfg["spread_duration"])
    if start is None:
        start = _first_start(composite, baa_lt, oas, cfg)
    rows = []
    for offset, sc in enumerate(phase_scores(composite, baa_lt, oas, cfg)):
        daily = money._pnl(sc, unit, cfg["delay"])
        sub = evidence._subperiods(daily, start, end)
        rows.append({"offset": offset, "all": evidence._money_py(daily, start, end),
                     "outside": sub.get("outside 2007-2009", np.nan), "crisis": sub.get("2007-2009", np.nan)})
    return pd.DataFrame(rows)


def difference_test(frozen: pd.Series, challenger: pd.Series, baa_lt: pd.Series, target: pd.Series, cfg: dict,
                    start: pd.Timestamp | None, end: pd.Timestamp, min_shift: int = 12) -> dict:
    """Is the challenger's disagreement with the frozen composite better timed than chance?

    On each decision date the difference of the two scores is a position of its own; its money is the challenger's
    money less the frozen composite's. The no-skill reference is that path shifted circularly by k decision dates, for
    every k from min_shift to n - min_shift, in every phase, averaged over the phases for each k. p is the share of
    shifts that made at least as much as the actual path (the actual path counted among them)."""
    oas = target.loc[:end]
    unit = money.unit_pnl(oas, cfg["spread_duration"])
    if start is None:
        start = _first_start(frozen, baa_lt, oas, cfg)
    years = (end - start).days / 365.25
    actual, shifted, differ = [], [], []
    for f, c in zip(phase_scores(frozen, baa_lt, oas, cfg), phase_scores(challenger, baa_lt, oas, cfg)):
        if not f.index.equals(c.index):
            raise ValueError("the two composites are not scored on the same decision dates")
        d = (c - f).astype(float)
        v = d.to_numpy()
        actual.append(money._pnl(d, unit, cfg["delay"]).loc[start:end].sum() / years)
        shifted.append([money._pnl(pd.Series(np.roll(v, k), index=d.index), unit, cfg["delay"]).loc[start:end].sum() / years
                        for k in range(min_shift, len(v) - min_shift + 1)])
        differ.append(float((v != 0).mean()))
    n = min(len(s) for s in shifted)
    null = np.array([s[:n] for s in shifted]).mean(axis=0)
    m = float(np.mean(actual))
    return {"money": m, "null_mean": float(null.mean()), "null_sd": float(null.std()), "shifts": int(n),
            "p": float((1 + (null >= m).sum()) / (1 + n)), "share_differ": float(np.mean(differ))}


def verdict(frozen: pd.DataFrame, challenger: pd.DataFrame, floor: float) -> dict:
    """The rejection rule on phase means: above the frozen composite over the whole window and outside 2007-2009,
    and at least `floor` of its 2007-2009 money."""
    f, c = frozen[MEASURES].mean(), challenger[MEASURES].mean()
    out = {"beats_all": bool(c["all"] > f["all"]), "beats_outside": bool(c["outside"] > f["outside"]),
           "keeps_crisis": bool(c["crisis"] >= floor * f["crisis"])}
    return {**{f"frozen_{m}": float(f[m]) for m in MEASURES}, **{m: float(c[m]) for m in MEASURES}, **out,
            "passed": all(out.values())}


def phases_above(frozen: pd.DataFrame, challenger: pd.DataFrame) -> int:
    """Number of decision-day phases in which the challenger made more over the whole window than the frozen composite."""
    both = frozen.set_index("offset")[["all"]].join(challenger.set_index("offset")["all"].rename("challenger"), how="inner")
    if len(both) != len(frozen):
        raise ValueError("the two models were not measured on the same phases")
    return int((both["challenger"] > both["all"]).sum())


def carried(v1: dict, v2: dict) -> str | None:
    """The challenger taken forward: c1 when it passes, unless c2 passes and beats c1 on all three measures."""
    if v2["passed"] and (not v1["passed"] or all(v2[m] > v1[m] for m in MEASURES)):
        return "c2"
    return "c1" if v1["passed"] else None


def daily_score(composite: pd.Series, baa_lt: pd.Series, oas: pd.Series, cfg: dict, hold_days: int) -> pd.Series:
    """The composite's score decided on every trading day, from the day the decision-day grids start, with a score
    standing at least hold_days trading days."""
    first = crosscheck.trend(oas.dropna(), cfg["trend_window"]).first_valid_index()
    return evidence._scores(composite, baa_lt, oas, oas.index[oas.index >= first], {**cfg, "hold": hold_days})["composite"]


def schedule_test(score: pd.Series, frozen_scores: list[pd.Series], oas: pd.Series, cfg: dict, start: pd.Timestamp,
                  end: pd.Timestamp, min_shift: int) -> dict:
    """Is the position gap between `score` and the monthly rule better placed than chance?

    For each phase of the monthly rule, the position of `score` less the position of that phase is a daily position
    of its own; its money is the money of `score` less the money of the phase. The no-skill reference is that daily
    path shifted circularly inside [start, end] by k trading days, for every k from min_shift to n - min_shift,
    averaged over the phases for each k. p is the share of shifts that made at least as much as the actual path."""
    unit = money.unit_pnl(oas, cfg["spread_duration"]).loc[start:end].to_numpy()
    years = (end - start).days / 365.25

    def earning(sc: pd.Series) -> pd.Series:                                  # the position that earns each day's unit P&L
        return money.held(sc, oas.index, cfg["delay"]).shift(1).fillna(0.0)

    mine = earning(score)
    actual, null, differ = [], [], []
    for f in frozen_scores:
        gap = (mine - earning(f)).loc[start:end].to_numpy()
        actual.append(gap @ unit / years)
        null.append([np.roll(gap, k) @ unit / years for k in range(min_shift, len(gap) - min_shift + 1)])
        differ.append(float((gap != 0).mean()))
    null = np.mean(null, axis=0)
    m = float(np.mean(actual))
    return {"money": m, "null_mean": float(null.mean()), "null_sd": float(null.std()), "shifts": len(null),
            "p": float((1 + (null >= m).sum()) / (1 + len(null))), "share_differ": float(np.mean(differ))}


def shift_ic(x: pd.Series, y: pd.Series, predicted_sign: int, min_shift: int = 12) -> dict:
    """Rank IC of x against y on their common dates, with a one-sided p in the predicted direction: the share of
    circular shifts of x (by min_shift to n - min_shift observations) whose IC is at least as far that way."""
    d = pd.DataFrame({"x": x, "y": y}).dropna()
    rx, ry = d["x"].rank().to_numpy(), d["y"].rank().to_numpy()
    ic = float(np.corrcoef(rx, ry)[0, 1])
    null = np.array([np.corrcoef(np.roll(rx, k), ry)[0, 1] for k in range(min_shift, len(d) - min_shift + 1)])
    return {"n": len(d), "ic": ic, "p": float((1 + (predicted_sign * null >= predicted_sign * ic).sum()) / (1 + len(null)))}


def direction_stats(composite: pd.Series, target: pd.Series, horizon: int, dates: pd.DatetimeIndex) -> dict:
    """Raw call (no hold) against the target change `horizon` rows later, on `dates`: observations, share with the
    direction right (unchanged outcomes left out), share followed by wider spreads, and the rank IC of the composite
    against the change (positive: a high composite, then wider)."""
    d = pd.DataFrame({"c": composite, "fwd": target.shift(-horizon) - target}).reindex(dates).dropna()
    moved = d[d["fwd"] != 0]
    right = (moved["c"] > 0) == (moved["fwd"] > 0)                           # composite above zero is the call for wider
    return {"n": len(moved), "hit": float(right.mean()), "base_wider": float((moved["fwd"] > 0).mean()),
            "ic": float(d["c"].corr(d["fwd"], method="spearman"))}
