"""What the home model read on every monthly decision date, and how far a machine's own readings are from it.

config/reference_readings.csv holds the composite, the six theme z-scores and the 20 factor z-scores from the frozen
snapshot. They are the model's own output, not input data. scripts/transfer_check.py compares a machine's readings
with them factor by factor, so a wrong input (a different ticker, field, unit or start date) shows up by name.
"""
import pandas as pd

from ig_oas.config import CONFIG_DIR

FILE = CONFIG_DIR / "reference_readings.csv"
TOLERANCE = 0.25        # a z-score within this of the home reading counts as the same reading
MIN_SHARE = 0.95        # share of decision dates that must be within the tolerance


def readings(res: dict, dates: pd.DatetimeIndex) -> pd.DataFrame:
    """The composite, theme z-scores and live factor z-scores of a model result on `dates`."""
    live = [f["id"] for f in res["library"]["factors"] if f["weight"] > 0]
    frame = pd.concat([res["composite"].rename("composite"), res["theme_z"], res["out"]["z"][live]], axis=1)
    return frame.reindex(dates).rename_axis("date")


def load() -> pd.DataFrame:
    return pd.read_csv(FILE, parse_dates=["date"]).set_index("date")


def gaps(here: pd.DataFrame, ref: pd.DataFrame) -> pd.DataFrame:
    """One row per reference column, on the dates both frames hold. `within` is the share of the dates on which either
    side has a value where both have one and they agree within TOLERANCE, so a history that begins a few months
    earlier or later costs a little and one that begins years apart is named. Also the mean and the largest gap with
    its date, and the dates where only one side has a value."""
    dates = ref.index.intersection(here.index)
    rows = {}
    for col in ref.columns:
        r = ref.loc[dates, col]
        h = here.loc[dates, col] if col in here else pd.Series(float("nan"), index=dates)
        both = r.notna() & h.notna()
        d = (h - r).abs()[both]
        only_here, only_home = int((h.notna() & r.isna()).sum()), int((r.notna() & h.isna()).sum())
        either = int((r.notna() | h.notna()).sum())
        within = float((d <= TOLERANCE).sum() / either) if either else 0.0
        rows[col] = {"dates": either, "within": within, "mean_gap": float(d.mean()) if len(d) else float("nan"),
                     "max_gap": float(d.max()) if len(d) else float("nan"), "worst": d.idxmax() if len(d) else pd.NaT,
                     "only_here": only_here, "only_home": only_home,
                     "ok": bool(len(d) > 0 and within >= MIN_SHARE)}
    return pd.DataFrame.from_dict(rows, orient="index")


def report(g: pd.DataFrame, names: dict[str, str]) -> list[str]:
    """Lines for the transfer check: one summary, then one line per reading that is not the home reading, worst first.
    `names` gives each factor's name and inputs for the line."""
    bad = g[~g["ok"]].sort_values("within")
    lines = [f"readings: {int(g['ok'].sum())} of {len(g)} match the home model (within {TOLERANCE} on {MIN_SHARE:.0%} or more of "
             f"{int(g['dates'].max())} monthly decision dates): {'PASS' if bad.empty else 'CHECK'}"]
    for col, r in bad.iterrows():
        where = f", largest {r['max_gap']:.2f} on {r['worst']:%Y-%m-%d}" if pd.notna(r["worst"]) else ""
        extra = "".join(f"; {n} dates with a value {side}" for n, side in ((r["only_here"], "here but not at home"), (r["only_home"], "at home but not here")) if n)
        label = f"{col} {names[col]}" if col in names else col
        found = (f"within tolerance on {r['within']:.0%} of {int(r['dates'])} dates, mean gap {r['mean_gap']:.2f}{where}" if pd.notna(r["worst"])
                 else "no date with a value on both sides")
        lines.append(f"  {label}: {found}{extra}")
    return lines


def committed_money(ch: dict, index_first: pd.Timestamp, evidence_first: pd.Timestamp, slack_days: int = 7) -> tuple[dict | None, str]:
    """The committed money figures a machine compares its own with, and the window they cover. Where the index
    history covers the evidence they are the report's (344 and 436). Where it begins later they are the figures
    measured at home on the ICE index cut to begin on the same date (config/challenger.yaml, reproduce_from), if such
    a date is within `slack_days`. None when there is nothing to compare with."""
    if index_first <= evidence_first:
        return ch["reproduce"], "1997-05 to 2019-12"
    for date, figures in ch.get("reproduce_from", {}).items():
        if abs((pd.Timestamp(date) - index_first).days) <= slack_days:
            return figures, figures["window"]
    return None, ""
