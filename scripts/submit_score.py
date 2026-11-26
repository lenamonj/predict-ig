"""Record the score that was submitted to the firm's model. The log is records/score_log.csv (this machine's own record, not in git).

Usage: python scripts/submit_score.py <-1|0|1> --reason "why" [--date YYYY-MM-DD]
"""
import argparse
import sys

import pandas as pd

from ig_oas import records
from ig_oas.config import ROOT, load_score_config


MAX_READING_AGE_DAYS = 7      # the model score logged beside a submission must come from a recent reading


def main() -> None:
    parser = argparse.ArgumentParser(description="Record the score submitted to the firm's model.")
    parser.add_argument("score", type=int, choices=[-1, 0, 1])
    parser.add_argument("--reason", required=True)
    parser.add_argument("--date", default=None, help="YYYY-MM-DD, default today")
    args = parser.parse_args()
    paths = load_score_config()["paths"]
    date = pd.Timestamp(args.date) if args.date else pd.Timestamp.today().normalize()
    history = ROOT / paths["run_history"]
    readings = pd.read_parquet(history).sort_values("asof") if history.exists() else pd.DataFrame({"asof": []})
    readings = readings[readings["asof"] <= date]
    if readings.empty or (date - readings["asof"].iloc[-1]).days > MAX_READING_AGE_DAYS:
        sys.exit(f"no model reading within {MAX_READING_AGE_DAYS} days before {date.date()}: run scripts/score_today.py first")
    model_score = int(readings["model_score"].iloc[-1])
    records.submit(ROOT / paths["score_log"], date, args.score, args.reason, model_score, pd.Timestamp.now().floor("s"))
    shown = f"{args.score:+d}" if args.score else "0"
    print(f"recorded {shown} for {date.date()} (model score {model_score:+d}, "
          f"{'an override' if args.score != model_score else 'following the model'})")


if __name__ == "__main__":
    main()
