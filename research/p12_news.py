"""News theme study (c4). Offline: frozen snapshot, target store and the external files named in config/challenger.yaml.
Run in isolated mode from committed code:

    python -I research/p12_news.py replicate   pre-1997 check of policy uncertainty; creates research/12_news.md
    python -I research/p12_news.py dev         the development run; appended once
    python -I research/p12_news.py look        2020 to latest, only after a pass; appended once
"""
import subprocess
import sys

import numpy as np
import pandas as pd

from ig_oas.backtest import challenger_eval as E
from ig_oas.backtest import evidence
from ig_oas.config import ROOT, load_challenger_config, load_score_config, load_settings
from ig_oas.data import external, snapshot, target_store
from ig_oas.data.panel import on_calendar
from ig_oas.features.zscore import trailing_z
from ig_oas.models import challenger
from ig_oas.models import direction as D
from ig_oas.models.score import decision_dates

SPEC = "docs/superpowers/specs/2026-11-24-news-theme-design.md"
REP_HEADING = "## Pre-1997 check: policy uncertainty against the Moody's Baa spread"
DEV_HEADING = "## Development sample (1997-05 to 2019-12)"
LOOK_HEADING = "## 2020 to latest (one look, not a clean sample)"
NAMES = {"composite": "frozen composite", "c4": "c4 with the news theme"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def committed() -> str | None:
    """Short commit hash, or None when tracked files have uncommitted changes."""
    return None if git("status", "--porcelain", "--untracked-files=no") else git("rev-parse", "--short", "HEAD")


def md(df: pd.DataFrame, index: bool = True) -> str:
    return df.to_markdown(index=index, disable_numparse=True)


def replicate(cfg: dict, ch: dict) -> int:
    news = ch["news"]
    r, files, report = news["replicate"], news["files"], ROOT / news["report"]
    commit = committed()
    if report.exists() or commit is None:
        print("the report exists already, or tracked files are uncommitted")
        return 1
    epu = external.epu_historical(ROOT / files["epu_hist"])
    monthly = pd.read_csv(ROOT / files["moodys_monthly"], index_col=0, parse_dates=True)
    spread = (monthly["BAA"] - monthly["LTGOVTBD"]).dropna()
    factors = {"level (predicted IC below zero)": (trailing_z(epu, r["window"], r["min_periods"], r["clip"]), -1),
               "one-month change (predicted IC above zero)": (trailing_z(np.log(epu).diff(), r["window"], r["min_periods"], r["clip"]), 1)}
    outcome = spread.shift(-(r["skip"] + r["horizon"])) - spread.shift(-r["skip"])
    rows = []
    for first in (r["first"], r["sub_first"]):
        for name, (x, sign) in factors.items():
            s = E.shift_ic(x.loc[first:r["last"]], outcome.loc[first:r["last"]], sign, news["min_shift"])
            rows.append({"signal months": f"{first} to {r['last']}", "factor": name, "months": s["n"], "rank IC": f"{s['ic']:+.3f}",
                         "one-sided p": f"{s['p']:.3f}", "sign as predicted": "yes" if sign * s["ic"] > 0 else "no"})
    table = pd.DataFrame(rows)
    text = ["# News theme (c4): evidence", "",
            f"Design and rules: `{SPEC}`, fixed before any run. Every section below is written once.", "",
            REP_HEADING, "",
            f"Written by `research/p12_news.py replicate` at commit `{commit}`, before the development run.", "",
            f"- Monthly. Factor: the historical policy uncertainty index (Baker, Bloom and Davis, six newspapers, 1900 to 2014) against its own trailing "
            f"{r['window']} months (at least {r['min_periods']}), capped at {r['clip']}; and its one-month log change, standardized the same way.",
            f"- Outcome: Moody's Baa yield less the long-term government yield (FRED `BAA`, `LTGOVTBD`), month t+{r['skip'] + r['horizon']} less month t+{r['skip']}.",
            f"- p: the share of circular shifts of the factor ({news['min_shift']} months or more) with an IC at least as far in the predicted direction.",
            "- This sample has never been scored in this repo. It cannot pass or fail the challenger.", "", md(table, index=False), ""]
    report.write_text("\n".join(text), encoding="utf-8")
    print(table.to_string(index=False))
    print(f"wrote {report.relative_to(ROOT)}")
    return 0


def news_series(news: dict, mode: str) -> tuple[pd.Series, pd.Series]:
    """SF Fed sentiment and daily EPU from the vintages the design names for each mode."""
    f = {k: ROOT / v for k, v in news["files"].items()}
    if mode == "dev":
        return external.sf_news(f["sf_dev"]), external.epu_daily(f["epu_dev"])
    return (external.splice(external.sf_news(f["sf_dev"]), external.sf_news(f["sf_2024"]), external.sf_news(f["sf_now"])),
            external.epu_daily(f["epu_now"]))


def load_inputs(cfg: dict, ch: dict, mode: str, end: pd.Timestamp | None) -> dict:
    news, paths, settings = ch["news"], cfg["paths"], load_settings()
    panel = snapshot.load_panel(ROOT / paths["snapshot_root"], ROOT / paths["snapshot_manifest"]).loc[:end]
    frozen = D.run(panel, settings, cfg["composite"])
    sf, epu = news_series(news, mode)
    wide = panel.copy()
    wide["SF_NEWS"] = external.available(sf, news["lag_days"]["SF_NEWS"], panel.index)
    wide["EPU_D"] = external.available(epu, news["lag_days"]["EPU_D"], panel.index)
    res = challenger.with_factors(wide, settings, cfg["composite"], news["factors"], news["theme"])
    live = sum(1 for f in res["library"]["factors"] if f["weight"] > 0)
    old = [t for t in res["theme_z"].columns if t not in news["theme"]]
    if live != news["live_factors"] or not res["theme_z"][old].equals(frozen["theme_z"][old]):
        raise ValueError("c4 is not the frozen composite plus the news theme")
    target = on_calendar(target_store.read(ROOT / paths["target_store"], cfg["target"]).loc[:panel.index[-1]], panel.index)
    ids = [f["id"] for f in news["factors"]]
    return {"frozen": frozen, "c4": res, "baa_lt": panel["BAA_LT"], "target": target,
            "first": res["out"]["z"][ids].apply(lambda s: s.first_valid_index()), "last_news": {"SF_NEWS": sf.index[-1], "EPU_D": epu.index[-1]}}


def money_tables(series: dict, baa_lt: pd.Series, target: pd.Series, cfg: dict, start: pd.Timestamp | None, end: pd.Timestamp) -> tuple[dict, dict, list[str]]:
    tables = {k: evidence.build(s, baa_lt, target, cfg, start, end) for k, s in series.items()}
    periods = {k: E.phase_periods(s, baa_lt, target, cfg, start, end) for k, s in series.items()}
    means = pd.DataFrame({NAMES[k]: p[E.MEASURES].mean() for k, p in periods.items()}).T.dropna(axis=1)
    means = means.rename(columns={"all": "whole window", "outside": "outside 2007-2009", "crisis": "2007-2009"}).map(lambda v: f"{v:,.0f}")
    rows, sub = {}, {}
    for k, t in tables.items():
        rows[NAMES[k]], sub[NAMES[k]] = t["headline"].loc["composite"], t["subperiods"].loc["composite"]
        if k == "composite":
            rows["always +1"], sub["always +1"] = t["headline"].loc["always +1"], t["subperiods"].loc["always +1"]
    phases = pd.concat([t["phases"][t["phases"]["rule"] == "composite"].assign(rule=NAMES[k]) for k, t in tables.items()], ignore_index=True)
    text = ["### Money a year, mean over the 21 decision-day phases (timing of record)", "", md(means), "",
            "### First-of-month schedule (for information)", "", evidence._table(pd.DataFrame(rows).T), "",
            "### Money a year by sub-period, first-of-month schedule", "", evidence._table(pd.DataFrame(sub).T), "",
            "### Across the 21 decision-day phases: mean (minimum to maximum)", "", md(evidence._phase_ranges(phases)), "",
            f"### Calls of {NAMES['c4']} (first-of-month schedule, timing of record)", "", evidence._table(tables["c4"]["calls"], index=False), ""]
    return tables, periods, text


def dev(cfg: dict, ch: dict) -> int:
    news, report = ch["news"], ROOT / ch["news"]["report"]
    text, commit = report.read_text(encoding="utf-8") if report.exists() else "", committed()
    if REP_HEADING not in text or DEV_HEADING in text or commit is None:
        print("run replicate first; the development run is made once, from committed code")
        return 1
    end = pd.Timestamp(cfg["dev_end"])
    x = load_inputs(cfg, ch, "dev", end)
    series = {"composite": x["frozen"]["composite"], "c4": x["c4"]["composite"]}
    tables, periods, body = money_tables(series, x["baa_lt"], x["target"], cfg, None, end)

    got = {"phase_mean": round(periods["composite"]["all"].mean()), "first_of_month": round(tables["composite"]["headline"].loc["composite", "money_py"])}
    if got != ch["reproduce"]:
        print(f"STOP: the frozen composite gives {got}, the 09 report has {ch['reproduce']}. Nothing written.")
        return 1

    v = E.verdict(periods["composite"], periods["c4"], ch["crisis_floor"])
    t = E.difference_test(series["composite"], series["c4"], x["baa_lt"], x["target"], cfg, None, end, news["min_shift"])
    checks = [("1. whole window, phase mean above", f"{v['all']:,.0f} against {v['frozen_all']:,.0f}", v["beats_all"]),
              (f"2. difference test, p at or below {news['p_max']}", f"p = {t['p']:.3f}", t["p"] <= news["p_max"]),
              ("3. outside 2007-2009, phase mean above", f"{v['outside']:,.0f} against {v['frozen_outside']:,.0f}", v["beats_outside"]),
              (f"4. 2007-2009, at least {ch['crisis_floor']:.0%}", f"{v['crisis']:,.0f} against {v['frozen_crisis']:,.0f} ({v['crisis'] / v['frozen_crisis']:.0%})", v["keeps_crisis"])]
    passed = all(ok for _, _, ok in checks)
    rule = pd.DataFrame([{"condition": c, "c4 against the frozen composite": r, "met": "yes" if ok else "no"} for c, r, ok in checks])

    def diff_row(name: str, d: dict) -> dict:
        return {"challenger": name, "money a year against the frozen composite": f"{d['money']:+,.0f}", "displaced paths, mean (sd)": f"{d['null_mean']:+,.0f} ({d['null_sd']:,.0f})",
                "p": f"{d['p']:.3f}", "shifts": d["shifts"], "decision dates where the score differs": f"{d['share_differ']:.0%}"}

    old = challenger.build(x["frozen"]["theme_z"], x["frozen"]["library"]["themes"], x["target"], ch)
    calib = pd.DataFrame([diff_row(NAMES["c4"], t)] + [diff_row(f"{k} (earlier study, calibration)", E.difference_test(
        series["composite"], old[k], x["baa_lt"], x["target"], cfg, None, end, news["min_shift"])) for k in ("c1", "c2")])
    above = E.phases_above(periods["composite"], periods["c4"])

    start = tables["composite"]["calls"]["start"].min()
    dates = decision_dates(x["target"].index)
    dates = dates[dates >= start]
    stats = pd.DataFrame({NAMES[k]: E.direction_stats(s, x["target"], ch["horizon"], dates) for k, s in series.items()}).T
    stats = pd.DataFrame({"months": stats["n"].map("{:.0f}".format), "direction right": stats["hit"].map("{:.1%}".format),
                          "share followed by wider": stats["base_wider"].map("{:.1%}".format), "rank IC": stats["ic"].map("{:+.2f}".format)})
    tz = x["c4"]["theme_z"].reindex(dates)
    corr = tz.corr()["N"].drop("N").map("{:+.2f}".format).to_frame("correlation with the news theme").T

    out = ["", DEV_HEADING, "",
           f"Written by `research/p12_news.py dev` at commit `{commit}`.", "",
           f"- Outcomes to {end.date()}, same snapshot, target, yardstick, hold and timing of record as `research/09_six_month.md`. "
           f"Harness check: the frozen composite gives {got['phase_mean']}bp a year over the phases and {got['first_of_month']}bp on the first-of-month schedule, as in the 09 report.",
           "- c4: the frozen composite plus a seventh theme, News: " + "; ".join(f"{f['id']} {f['name']} (sign {f['sign']:+d}, weight {f['weight']})" for f in news["factors"]) + ". Nothing fitted.",
           f"- Vintages: SF Fed sentiment as captured 2022-04-25, usable {news['lag_days']['SF_NEWS']} calendar days after each date; daily EPU as captured 2019-12-29, usable "
           f"{news['lag_days']['EPU_D']} day after. File hashes: `{snapshot.sha256(ROOT / news['files']['sf_dev'])[:16]}`, `{snapshot.sha256(ROOT / news['files']['epu_dev'])[:16]}`.",
           "- First reading of each news factor: " + ", ".join(f"{k} {d:%Y-%m}" for k, d in x["first"].items()) + ".",
           "- In sample for every existing factor and sign. Fourth challenger scored on this sample on 2026-11-24.", "",
           "### Verdict", "", md(rule, index=False), "", f"Verdict: `{'PASS' if passed else 'REJECTED'}`", "",
           "### The difference test", "",
           "Money of the score difference (challenger less frozen composite), mean over the 21 phases, against the same path displaced in time by 12 decision dates or more.", "",
           md(calib, index=False), "", f"c4 is above the frozen composite in {above} of {len(periods['c4'])} phases (for information).", "",
           *body,
           f"### Direction at {ch['horizon']} trading days, first-of-month raw calls with no hold (for information)", "", md(stats), "",
           "### How much of the news theme is already in the others (first-of-month dates, inputs only)", "", md(corr), ""]
    with report.open("a", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(rule.to_string(index=False))
    print(calib.to_string(index=False))
    print(f"verdict: {'PASS' if passed else 'REJECTED'}\nappended to {report.relative_to(ROOT)}")
    return 0


def look(cfg: dict, ch: dict) -> int:
    news, report = ch["news"], ROOT / ch["news"]["report"]
    text, commit = report.read_text(encoding="utf-8") if report.exists() else "", committed()
    if "Verdict: `PASS`" not in text or LOOK_HEADING in text or commit is None:
        print("c4 did not pass, the look has been taken, or tracked files are uncommitted")
        return 1
    x = load_inputs(cfg, ch, "look", None)
    series = {"composite": x["frozen"]["composite"], "c4": x["c4"]["composite"]}
    start, end = pd.Timestamp(cfg["second_look_start"]), series["composite"].index[-1]
    _, periods, body = money_tables(series, x["baa_lt"], x["target"], cfg, start, end)
    t = E.difference_test(series["composite"], series["c4"], x["baa_lt"], x["target"], cfg, start, end, news["min_shift"])
    mine, frozen = periods["c4"]["all"].mean(), periods["composite"]["all"].mean()
    finding = "below zero" if mine < 0 else "below the frozen composite" if mine < frozen else "above the frozen composite"
    out = ["", LOOK_HEADING, "",
           f"- Taken once, at commit `{commit}`, on {start.date()} to {end.date()}. Paths continue from 1997; only money from {start.date()} is counted.",
           "- Not a clean sample: the frozen composite's calls here were known when c4 was defined. No pass mark.",
           f"- News inputs: SF Fed copies of 2022-04-25, 2024-05-02 and today spliced in that order (last value {x['last_news']['SF_NEWS'].date()}); today's EPU file (last value {x['last_news']['EPU_D'].date()}).",
           f"- c4: {mine:,.0f}bp a year over the 21 phases against {frozen:,.0f} for the frozen composite, above it in "
           f"{E.phases_above(periods['composite'], periods['c4'])} of {len(periods['c4'])} phases; difference test p = {t['p']:.3f}. Finding: {finding}.", "", *body]
    with report.open("a", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"c4: {mine:,.0f}bp a year; frozen composite: {frozen:,.0f}bp a year; p = {t['p']:.3f}; {finding}")
    return 0


if __name__ == "__main__":
    modes = {"replicate": replicate, "dev": dev, "look": look}
    if len(sys.argv) != 2 or sys.argv[1] not in modes:
        sys.exit(__doc__)
    sys.exit(modes[sys.argv[1]](load_score_config(), load_challenger_config()))
