"""The Bloomberg pull without Bloomberg: which series may be pulled, what each request asks for, what is charged,
what is checked and what is stored. scripts/bbg_pull.py supplies `fetch`, the one function that talks to the terminal:

    fetch(ticker, field, start, end) -> [(date, value), ...]      start and end as yyyymmdd

Order around every request: budget check, send, charge, validate, append. A request that fails is still charged.
"""
from pathlib import Path
from typing import Callable

import pandas as pd

from ig_oas.data import bbg_store

ROLE_ORDER = ("target", "analytic", "input", "candidate", "display")
VERIFY_DAYS = 10
LATE_DAYS = 7                 # a series that begins this many days after need_by is named as a late start
Fetch = Callable[[str, str, str, str], list[tuple]]


class PullError(Exception):
    pass


def pullable(series: dict, roles: tuple[str, ...] = ROLE_ORDER) -> tuple[list[str], dict[str, str]]:
    """Series ids that may be requested, in role order, and for every other series of those roles the reason it may not."""
    ok, refused = [], {}
    for role in roles:
        for sid, spec in series.items():
            if spec["role"] != role:
                continue
            reason = ("not confirmed on the terminal" if not spec["confirmed"] else "no ticker" if not spec["ticker"]
                      else "no field" if not spec["field"] else None)
            if reason:
                refused[sid] = reason
            else:
                ok.append(sid)
    return ok, refused


def validate(sid: str, spec: dict, rows: list[tuple], today: pd.Timestamp) -> pd.DataFrame:
    """Returned rows as (date, value) in the stored unit. Raises PullError on an empty answer, a date out of order or
    in the future, or a value outside the series' plausible range."""
    if not rows:
        raise PullError(f"{sid}: the request returned no rows")
    obs = pd.DataFrame(rows, columns=["date", "value"])
    obs["date"], obs["value"] = pd.to_datetime(obs["date"]).dt.normalize(), obs["value"].astype(float) * spec["scale"]
    if not obs["date"].is_monotonic_increasing or obs["date"].duplicated().any():
        raise PullError(f"{sid}: dates are not strictly increasing")
    if obs["date"].iloc[-1] > today:
        raise PullError(f"{sid}: a value is dated {obs['date'].iloc[-1].date()}, after {today.date()}, the last day asked for")
    lo, hi = spec["range"]
    bad = obs[(obs["value"] < lo) | (obs["value"] > hi) | obs["value"].isna()]
    if not bad.empty:
        row = bad.iloc[0]
        raise PullError(f"{sid}: {row['value']} on {row['date'].date()} is outside the plausible range {lo} to {hi} "
                        f"({len(bad)} of {len(obs)} values); check the unit and the scale")
    return obs


def request(sid: str, spec: dict, start: pd.Timestamp, end: pd.Timestamp, mode: str, fetch: Fetch, log_file: Path, budget: dict,
            now: Callable[[], pd.Timestamp]) -> list[tuple]:
    """One budgeted request. BudgetError is raised before anything is sent; the charge is written before the answer
    is used. A request that times out is sent, and charged, once more."""
    planned = bbg_store.planned_rows(start, end)
    for attempt in (1, 2):
        bbg_store.check(bbg_store.read_log(log_file), now(), planned, budget)
        row = {"when": now(), "mode": mode, "series": sid, "ticker": spec["ticker"], "field": spec["field"],
               "start": f"{start:%Y-%m-%d}", "end": f"{end:%Y-%m-%d}", "planned": planned, "rows": 0}
        try:
            rows = fetch(spec["ticker"], spec["field"], f"{start:%Y%m%d}", f"{end:%Y%m%d}")
        except TimeoutError:
            bbg_store.charge(log_file, row)
            if attempt == 2:
                raise
            continue
        except Exception:
            bbg_store.charge(log_file, row)
            raise
        bbg_store.charge(log_file, {**row, "rows": len(rows)})
        return rows
    raise AssertionError("unreachable")


def log_restatements(log_file: Path, sid: str, restated: pd.DataFrame, when: pd.Timestamp) -> None:
    if restated.empty:
        return
    log_file.parent.mkdir(parents=True, exist_ok=True)
    restated.assign(when=when, series=sid)[["when", "series", "date", "stored", "now"]].to_csv(
        log_file, mode="a", header=not log_file.exists(), index=False)


def run(cfg: dict, mode: str, fetch: Fetch, root: Path, today: pd.Timestamp, roles: tuple[str, ...] = ROLE_ORDER,
        now: Callable[[], pd.Timestamp] = pd.Timestamp.now) -> dict:
    """verify: the last 10 calendar days of every pullable series, nothing stored.
    backfill: everything not stored yet, from each series' start. daily: the newest days of every stored series.
    Both store values through yesterday only: a stored value is never overwritten, so a value read for today before
    the close would stay as that day's close for good.

    Returns rows (one per series: status and what was added), refused, and `stopped`: the budget message when the
    budget ended the run, else None. A failure in a target series raises; in any other series it is reported in its
    row and the run goes on."""
    if mode not in ("verify", "backfill", "daily"):
        raise ValueError(f"unknown mode {mode}")
    store, log_file, budget = root / cfg["store"], root / cfg["usage_log"], cfg["budget"]
    ids, refused = pullable(cfg["series"], roles)
    out, stopped = [], None
    last = today if mode == "verify" else today - pd.Timedelta(days=1)        # the last day whose values are final
    for sid in ids:
        spec = cfg["series"][sid]
        if mode == "verify":
            windows = [(today - pd.Timedelta(days=VERIFY_DAYS), today)]
        elif mode == "daily" and bbg_store.read(store, sid).empty:
            out.append({"series": sid, "status": "nothing stored yet: run backfill first", "added": 0, "restated": 0})
            continue
        else:
            first = pd.Timestamp(spec.get("start", cfg["history_start"]))
            windows = bbg_store.missing_windows(store, sid, first, last, budget["max_rows_per_request"], budget["daily_overlap_days"])
        row = {"series": sid, "status": "ok", "added": 0, "restated": 0}
        try:
            for start, end in windows:
                obs = validate(sid, spec, request(sid, spec, start, end, mode, fetch, log_file, budget, now), last)
                row.update(last_date=obs["date"].iloc[-1].date(), last_value=float(obs["value"].iloc[-1]), rows=len(obs))
                if mode != "verify":
                    added, restated = bbg_store.append(store, sid, obs, now())
                    log_restatements(root / cfg["restatement_log"], sid, restated, now())
                    row["added"] += added
                    row["restated"] += len(restated)
        except bbg_store.BudgetError as e:
            row["status"], stopped = "stopped by the budget", str(e)
            out.append(row)
            break
        except (PullError, TimeoutError, RuntimeError) as e:
            if spec["role"] == "target":
                raise
            row["status"] = f"FAILED: {e}"
        stored = bbg_store.read(store, sid)
        if mode != "verify" and not stored.empty:
            used = stored if "ffill_limit_days" in spec else bbg_store.daily_part(stored)     # what the model can use
            row["first"], stored = used["date"].min().date(), used
            if row["status"] == "ok" and spec.get("need_by") and stored["date"].min() > pd.Timestamp(spec["need_by"]) + pd.Timedelta(days=LATE_DAYS):
                row["status"] = f"LATE START: begins {row['first']}, the home series begins {spec['need_by']}"
        out.append(row)
    used = bbg_store.spent(bbg_store.read_log(log_file), now(), budget["window_hours"])
    return {"rows": pd.DataFrame(out), "refused": refused, "stopped": stopped, "used": used}
