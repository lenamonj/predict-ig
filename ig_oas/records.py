"""Records under records/ (each machine's own, not in git): the scores Jeff submitted, the decision dates on which the model made no change
because an input did not arrive, and the tripwires that fired. Plain CSV, appended, never edited by code."""
from pathlib import Path

import pandas as pd


def submit(log_file: Path, date: pd.Timestamp, score: int, reason: str, model_score: int, recorded_at: pd.Timestamp) -> None:
    """Record a submitted score. It is an override whenever it differs from the model's score on that date."""
    if score not in (-1, 0, 1):
        raise ValueError(f"score must be -1, 0 or 1, not {score}")
    if not reason.strip():
        raise ValueError("a reason is required")
    if log_file.exists():
        last = pd.read_csv(log_file, parse_dates=["date"])["date"].iloc[-1]
        if date < last:
            raise ValueError(f"{date.date()} is earlier than the last recorded date, {last.date()}")
    row = pd.DataFrame([{"date": date.date(), "score": score, "reason": reason.strip(), "model_score": model_score,
                         "override": score != model_score, "recorded_at": recorded_at}])
    log_file.parent.mkdir(parents=True, exist_ok=True)
    row.to_csv(log_file, mode="a", header=not log_file.exists(), index=False)


def as_submitted(log_file: Path) -> pd.Series:
    """Submitted score by date; the last entry wins for a repeated date. Empty if nothing was recorded."""
    if not log_file.exists():
        return pd.Series(dtype=int)
    log = pd.read_csv(log_file, parse_dates=["date"])
    return log.drop_duplicates("date", keep="last").set_index("date")["score"].astype(int)


def gate_failures(log_file: Path) -> pd.DataFrame:
    if not log_file.exists():
        return pd.DataFrame({"date": pd.to_datetime([]), "series": [], "recorded_at": []})
    return pd.read_csv(log_file, parse_dates=["date", "recorded_at"])


def log_gate_failure(log_file: Path, date: pd.Timestamp, series: str, recorded_at: pd.Timestamp) -> None:
    """Record, once, a decision date on which the model made no change because `series` was not in on time."""
    if (gate_failures(log_file)["date"] == date).any():
        return
    log_file.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([{"date": date.date(), "series": series, "recorded_at": recorded_at}]).to_csv(
        log_file, mode="a", header=not log_file.exists(), index=False)


def tripwire_log(log_file: Path) -> pd.DataFrame:
    if not log_file.exists():
        return pd.DataFrame({"date": pd.to_datetime([]), "tripwire": [], "state": [], "recorded_at": []})
    return pd.read_csv(log_file, parse_dates=["date", "recorded_at"])


def log_tripwires(log_file: Path, date: pd.Timestamp, fired: list[str], recorded_at: pd.Timestamp) -> list[tuple[str, str]]:
    """Record every tripwire that started or stopped firing since the last entry: one row when it starts ("fired") and
    one when it stops ("cleared"), each with the reading date. A tripwire that keeps firing adds nothing. Returns the
    (tripwire, state) pairs that were added."""
    log = tripwire_log(log_file)
    last = log.drop_duplicates("tripwire", keep="last").set_index("tripwire")["state"]
    firing = set(last[last == "fired"].index)
    changes = [(name, "fired") for name in fired if name not in firing] + [(name, "cleared") for name in sorted(firing - set(fired))]
    if changes:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        rows = [{"date": date.date(), "tripwire": name, "state": state, "recorded_at": recorded_at} for name, state in changes]
        pd.DataFrame(rows).to_csv(log_file, mode="a", header=not log_file.exists(), index=False)
    return changes
