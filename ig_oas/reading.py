"""The daily reading: which inputs are in, the model's score and since when, the cross-check and what was submitted.

A reading is final for a date once every input has its value for that date. At home most FRED series arrive one
business day late, so the latest complete date is usually yesterday; later dates are pending, which is not a failure.
"""
from pathlib import Path

import pandas as pd

from ig_oas.backtest import forward, money
from ig_oas.data.panel import trading_calendar
from ig_oas.models import crosscheck, direction, score
from ig_oas.scoring.scorecard import raw_inputs


class ReadingError(Exception):
    """The reading cannot be made honestly from what was pulled. Nothing is recorded when this is raised."""


def model_inputs(score_cfg: dict, settings: dict) -> list[str]:
    """Raw input series of the composite's weighted factors."""
    factors = direction.direction_library(score_cfg["composite"])["factors"]
    return sorted({s for f in factors if f["weight"] > 0 for s in raw_inputs(f, settings["derived"])})


def completeness(status: pd.DataFrame, inputs: list[str], series_map: dict, asof: pd.Timestamp, cal: pd.DatetimeIndex) -> pd.DataFrame:
    """Per input: its last observation, the observation date the reading for `asof` needs, and whether it is in.
    A series that has moved past the needed date counts as in: no value for that date will come any more."""
    last = status.set_index("series")["last_obs"]
    rows = []
    for sid in inputs:
        obs = pd.Timestamp(last[sid]) if sid in last.index and pd.notna(last[sid]) else pd.NaT
        needed = asof - pd.Timedelta(days=series_map[sid]["lag_days"])
        expected = cal[max(cal.searchsorted(needed, side="right") - 1, 0)]
        rows.append({"series": sid, "last_obs": obs, "expected": expected, "complete": bool(pd.notna(obs) and obs >= expected)})
    return pd.DataFrame(rows)


def latest_complete(status: pd.DataFrame, inputs: list[str], series_map: dict, cal: pd.DatetimeIndex) -> pd.Timestamp:
    """Last date of the calendar for which every input is in."""
    first = completeness(status, inputs, series_map, cal[0], cal)
    missing = first.loc[first["last_obs"].isna(), "series"].tolist()
    if missing:
        raise ValueError(f"no observation at all for {', '.join(missing)}; no reading can be made")
    for asof in cal[::-1]:
        if completeness(status, inputs, series_map, asof, cal)["complete"].all():
            return asof
    raise ValueError("no date on the calendar has every input")


def decision_status(decision: pd.Timestamp, today: pd.Timestamp, cal: pd.DatetimeIndex, status: pd.DataFrame, inputs: list[str],
                    series_map: dict, limit: int) -> tuple[str, str | None]:
    """complete; or pending while fewer than `limit` trading days have passed since the decision date; or expired."""
    c = completeness(status, inputs, series_map, decision, cal)
    if c["complete"].all():
        return "complete", None
    passed = cal.searchsorted(today, side="right") - 1 - cal.get_loc(decision)
    return ("expired" if passed >= limit else "pending"), c.loc[~c["complete"], "series"].iloc[0]


def provider_notes(status: pd.DataFrame, inputs: list[str]) -> dict[str, str]:
    """What a provider reported about an input, by series: a failed download served from an older cache, for example."""
    out = {}
    for row in status[status["series"].isin(inputs)].to_dict("records"):
        said = [row[k] for k in ("note", "error") if isinstance(row.get(k), str) and row[k]]
        if said:
            out[row["series"]] = "; ".join(said)
    return out


def failed_pulls(status: pd.DataFrame, inputs: list[str]) -> list[str]:
    """Inputs whose download failed in this pull, so that their values, if any, come from an older cache."""
    rows = status[status["series"].isin(inputs)].to_dict("records")
    return [row["series"] for row in rows if isinstance(row.get("error"), str) and row["error"]]


def shadow_reading(comp: pd.Series, model: pd.Series, oas: pd.Series, score_cfg: dict, shadow: dict) -> dict:
    """The shadow schedule beside the model: the same composite decided on every trading day with a hold in trading
    days (research/13_schedule.md). It has no vote. Its path starts where the study's did, on the first date the
    target has a trend, and its money is counted from `shadow_since` beside the model's over the same days."""
    first = crosscheck.trend(oas.dropna(), score_cfg["trend_window"]).first_valid_index()
    path = score.score_on(comp, comp.index[comp.index >= first], shadow["hold_days"])
    since, start = path[path.ne(path.shift())].index[-1], pd.Timestamp(shadow["shadow_since"])
    sd, delay = score_cfg["spread_duration"], score_cfg["delay"]
    return {"score": int(path.iloc[-1]), "since": since, "change_allowed_next": bool(len(path.loc[since:]) >= shadow["hold_days"]),
            "hold_days": shadow["hold_days"], "from": start, "money": float(money.pnl(path, oas, sd, delay).loc[start:].sum()),
            "model_money": float(money.pnl(model, oas, sd, delay).loc[start:].sum())}


def build(composite: pd.Series, theme_z: pd.DataFrame, status: pd.DataFrame, target: pd.Series, inputs: list[str], score_cfg: dict,
          series_map: dict, today: pd.Timestamp, gate_log: pd.DataFrame, submitted: pd.Series, factor_z: pd.DataFrame | None = None,
          recorded: pd.Timestamp | None = None, target_asof: pd.Timestamp | None = None, shadow: dict | None = None) -> dict:
    """Everything the daily reading shows, as of the latest date with every input in. The calendar is composite.index.

    Raises ReadingError when the pull cannot support an honest reading: when it ends before `recorded`, the date of the
    last reading already written to the history, or when a factor in `factor_z` has no value on the reading date (the
    composite would silently be made from the remaining factors)."""
    cal = composite.index[composite.index <= today]
    asof = latest_complete(status, inputs, series_map, cal)
    if recorded is not None and asof < recorded:
        c = completeness(status, inputs, series_map, recorded, cal)
        raise ReadingError(f"the reading for {recorded.date()} is already recorded, but {', '.join(c.loc[~c['complete'], 'series'])} "
                           f"now ends before it: the pull has lost values it had")
    if factor_z is not None:
        gone = factor_z.columns[factor_z.loc[asof].isna()].tolist()
        if gone:
            raise ReadingError(f"no value on {asof.date()} for factor(s) {', '.join(gone)}: an input is short of history, "
                               f"and the composite would be made from the remaining factors")
    comp = composite.loc[:asof]
    decisions = score.decision_dates(cal)
    done = decisions[decisions <= asof]
    model = score.score_on(comp, done, score_cfg["hold"], skip=gate_log["date"])
    since = model[model.ne(model.shift())].index[-1]

    # every decision date after the reading date is undecided: pending for a few days, then expired for good
    later = decisions[decisions > asof]
    pending = [(d, *decision_status(d, today, cal, status, inputs, series_map, score_cfg["incomplete_after_days"])) for d in later]
    pending = [p for p in pending if p[1] != "complete"]
    month = asof + pd.offsets.MonthBegin(1)
    next_decision = later[0] if len(later) else trading_calendar(f"{month:%Y-%m-%d}", month + pd.Timedelta(days=10))[0]

    gate = crosscheck.live_gate(target.loc[:asof], done, score_cfg["hold"], score_cfg["trend_window"])
    view = int(gate.iloc[-1]) if len(gate) else 0
    sent = submitted.loc[:today]
    freeze = pd.Timestamp(score_cfg["freeze_date"]) if score_cfg.get("freeze_date") else None
    oas, sd, delay = target.loc[:asof], score_cfg["spread_duration"], score_cfg["delay"]
    record_since = forward.record(model, sent, oas, sd, delay, freeze) if freeze is not None else None
    wires = forward.tripwires(model, oas, sd, delay, freeze, gate, score_cfg.get("tripwire_call_loss_bp"), asof) if freeze is not None else []
    return {"asof": asof, "forward": record_since, "tripwires": wires, "inputs": completeness(status, inputs, series_map, asof, cal),
            "shadow": shadow_reading(comp, model, oas, score_cfg, shadow) if shadow is not None else None,
            "notes": provider_notes(status, inputs), "target_asof": target_asof, "pending": pending,
            "expired": [(d, sid) for d, state, sid in pending if state == "expired"],
            "composite": float(comp.iloc[-1]), "theme_z": theme_z.loc[asof].dropna().to_dict(),
            "raw_call": -1 if comp.iloc[-1] > 0 else 1, "model_score": int(model.iloc[-1]), "model_since": since,
            "next_decision": next_decision, "change_allowed_next": bool(len(model.loc[since:]) >= score_cfg["hold"]),
            "crosscheck": "silent" if view == 0 else ("agrees" if view == model.iloc[-1] else "disagrees"),
            "submitted_score": int(sent.iloc[-1]) if len(sent) else None,
            "submitted_since": sent[sent.ne(sent.shift())].index[-1] if len(sent) else None, "model": model}


def _input_dates(inputs: pd.DataFrame) -> str:
    """Last observation dates of the inputs, newest first: a count where many share a date, names for the few."""
    groups = inputs.groupby("last_obs")["series"].apply(list).sort_index(ascending=False)
    return ", ".join(f"{d.date()} ({len(names)} inputs)" if len(names) > 3 else f"{d.date()} ({', '.join(names)})" for d, names in groups.items())


def render(r: dict) -> str:
    lines = [f"Reading for {r['asof'].date()}, the latest date with every input in",
             f"inputs last observed: {_input_dates(r['inputs'])}"]
    lines += [f"input note, {sid}: {note}" for sid, note in r["notes"].items()]
    if r["target_asof"] is not None:
        behind = " (behind the reading date: the cross-check, forward record and tripwires use the last value)" if r["target_asof"] < r["asof"] else ""
        lines.append(f"target observed to {r['target_asof'].date()}{behind}")
    lines += [f"composite {r['composite']:+.2f} (above zero = pressure for wider spreads), raw call {r['raw_call']:+d}",
              "theme z: " + ", ".join(f"{t} {z:+.2f}" for t, z in r["theme_z"].items()),
              f"model score {r['model_score']:+d} since {r['model_since'].date()}; next decision {r['next_decision'].date()}, "
              f"a change is {'allowed' if r['change_allowed_next'] else 'not allowed yet (minimum hold)'}",
              f"cross-check {r['crosscheck']} (index-only valuation and trend; no vote)",
              "as submitted: nothing recorded" if r["submitted_score"] is None
              else f"as submitted {r['submitted_score']:+d} since {r['submitted_since'].date()}" if r["submitted_score"]
              else f"as submitted 0 since {r['submitted_since'].date()}"]
    if r.get("forward") is not None:
        fw = r["forward"]
        since = f" {fw['since'].date()}" if "since" in fw else ""
        lines.append(f"forward record since{since}: model only {fw['model_only']:+.0f}bp, as submitted {fw['as_submitted']:+.0f}bp")
    lines.append("tripwires: " + (", ".join(r["tripwires"]) if r.get("tripwires") else "none"))
    if r.get("shadow") is not None:
        sh = r["shadow"]
        lines.append(f"shadow schedule (any trading day, {sh['hold_days']}-day hold; no vote): {sh['score']:+d} since {sh['since'].date()}, "
                     f"a change is {'allowed' if sh['change_allowed_next'] else 'not allowed yet'}; "
                     f"since {sh['from'].date()}: shadow {sh['money']:+.0f}bp, model {sh['model_money']:+.0f}bp")
    for day, state, sid in r["pending"]:
        lines.append(f"decision of {day.date()} is {state}: waiting for {sid}" if state == "pending"
                     else f"decision of {day.date()} expired: {sid} did not arrive in time, so the model makes no change that month")
    return "\n".join(lines)


def record(history_file: Path, row: dict) -> bool:
    """Append a final reading. A date already in the history is never rewritten."""
    new = pd.DataFrame([row])
    if history_file.exists():
        old = pd.read_parquet(history_file)
        if (old["asof"] == row["asof"]).any():
            return False
        new = pd.concat([old, new], ignore_index=True)
    history_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = history_file.with_suffix(".tmp")                                   # written whole, then swapped in
    new.sort_values("asof").reset_index(drop=True).to_parquet(tmp, index=False)
    tmp.replace(history_file)
    return True


def history_rows(composite: pd.Series, model: pd.Series, dates: pd.DatetimeIndex) -> list[dict]:
    """One history row per date: the composite, the raw call and the model score in force on that date."""
    in_force = model.reindex(composite.index, method="ffill")
    return [{"asof": d, "composite": float(composite[d]), "raw_call": -1 if composite[d] > 0 else 1, "model_score": int(in_force[d])}
            for d in dates if pd.notna(in_force[d]) and pd.notna(composite[d])]


def record_all(history_file: Path, rows: list[dict]) -> int:
    """Record rows oldest first, skipping dates already present. Returns the number added."""
    return sum(record(history_file, row) for row in sorted(rows, key=lambda row: row["asof"]))
