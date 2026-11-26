"""Candidate blocks from Bloomberg and FRED data: one test each against the frozen composite, development sample only.
Definitions and the rejection rule: config/bloomberg.yaml, fixed before any run. Instructions: copilot-implement.md.
Run in isolated mode from committed code:

    python -I research/p14_bloomberg.py check b6    is the block ready? Loads its data and prints each factor's first
                                                    reading. Measures no money and writes nothing: not a look at the sample
    python -I research/p14_bloomberg.py dev b6      the test; appended once to research/14_bloomberg.md

Where the frozen snapshot is present (home) the frozen composite must reproduce the committed 344 and 436 exactly;
elsewhere it is built from the machine's own inputs and must come within the transfer tolerance. No outcome after the
end of the development sample is read, for any block, pass or fail.
"""
import subprocess
import sys

import pandas as pd

from ig_oas import candidates
from ig_oas.backtest import block_test, reference
from ig_oas.config import ROOT, load_bloomberg_config, load_challenger_config, load_score_config, load_series_map, load_settings
from ig_oas.data import snapshot, target_store
from ig_oas.data.panel import on_calendar
from ig_oas.data.providers import fred
from ig_oas.models import challenger
from ig_oas.models import direction as D
from ig_oas.pipeline import build_panel_with_status

TITLE = "# Candidate blocks from Bloomberg and FRED data: evidence"
EVIDENCE_FIRST = pd.Timestamp("1996-12-31")   # where the index history behind research/09_six_month.md begins
TRANSFER_TOLERANCE = 0.20          # as scripts/transfer_check.py: money a year within 20% of the committed figures


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()


def committed() -> str | None:
    """Short commit hash, or None when tracked files have uncommitted changes."""
    return None if git("status", "--porcelain", "--untracked-files=no") else git("rev-parse", "--short", "HEAD")


def heading(name: str, block: dict) -> str:
    return f"## Block {name}: {block['name']}"


def load(cfg: dict, settings: dict, cand: dict, block: dict, end: pd.Timestamp) -> dict:
    """The frozen composite, the block's composite, the target and where the model's panel came from, all cut at `end`."""
    paths = cfg["paths"]
    root, manifest = ROOT / paths["snapshot_root"], ROOT / paths["snapshot_manifest"]
    try:
        panel, source, tolerance = snapshot.load_panel(root, manifest), "the frozen snapshot", 0.0
    except snapshot.SnapshotError:
        panel, _ = build_panel_with_status(settings, load_series_map(), pd.Timestamp.today().normalize())
        source, tolerance = f"this machine's own inputs (input_source: {settings['input_source']})", TRANSFER_TOLERANCE
    panel = panel.loc[:end]
    wide = panel.join(candidates.bbg_panel(panel.index, cand["series"], ROOT / cand["store"]))
    needed = {s for f in block["factors"] for s in f["inputs"]}
    if needed & set(cand["fred_series"]):
        used = {k: v for k, v in cand["fred_series"].items() if k in needed}
        wide = wide.join(candidates.fred_panel(panel.index, used, fred.get_client(), ROOT / settings["paths"]["cache"], settings["cache_max_age_hours"]))
    lacks = candidates.missing(block["factors"], wide)
    if lacks:
        return {"lacks": lacks}
    frozen = D.run(panel, settings, cfg["composite"])
    res = challenger.with_factors(wide, settings, cfg["composite"], block["factors"], block["themes"])
    touched = {f["theme"] for f in block["factors"]}
    same = [t for t in frozen["theme_z"].columns if t not in touched]
    if not res["theme_z"][same].equals(frozen["theme_z"][same]):
        raise ValueError("the block changed a theme it does not belong to")
    target = on_calendar(target_store.read(ROOT / paths["target_store"], cfg["target"]).loc[:panel.index[-1]], panel.index)
    ids = [f["id"] for f in block["factors"]]
    return {"lacks": [], "frozen": frozen["composite"], "block": res["composite"], "baa_lt": panel["BAA_LT"], "target": target,
            "first": res["out"]["z"][ids].apply(lambda s: s.first_valid_index()), "source": source, "tolerance": tolerance,
            "revised": sorted(s for s in needed if cand["fred_series"].get(s, {}).get("revised"))}


def ready(name: str, cand: dict, x: dict) -> list[str]:
    """Reasons the block may not be run. Empty when it may."""
    block, test = cand["blocks"][name], cand["test"]
    reasons = [f"{s} is not confirmed on the terminal" for f in block["factors"] for s in f["inputs"]
               if s in cand["series"] and not cand["series"][s]["confirmed"]]
    if x["lacks"]:
        return sorted(set(reasons)) + [f"no data for {', '.join(x['lacks'])}"]
    late = x["first"][x["first"].isna() | (x["first"] > pd.Timestamp(test["first_reading_by"]))]
    reasons += [f"{i} has its first z-score on {d.date() if pd.notna(d) else 'no date'}, after {test['first_reading_by']}: the block cannot be judged over 2007-2009"
                for i, d in late.items()]
    return sorted(set(reasons))


def main(argv: list[str]) -> int:
    cfg, settings, cand = load_score_config(), load_settings(), load_bloomberg_config()
    if len(argv) != 2 or argv[0] not in ("check", "dev") or argv[1] not in cand["blocks"]:
        sys.exit(__doc__)
    mode, name = argv
    block, test, end = cand["blocks"][name], cand["test"], pd.Timestamp(cfg["dev_end"])
    report = ROOT / test["report"]
    text = report.read_text(encoding="utf-8") if report.exists() else ""
    x = load(cfg, settings, cand, block, end)
    reasons = ready(name, cand, x)
    if heading(name, block) in text:
        reasons.append(f"{name} has been run: its section is in {test['report']}")
    if not x["lacks"]:
        print(f"model panel: {x['source']}; first readings: " + ", ".join(f"{i} {d:%Y-%m}" for i, d in x["first"].dropna().items()))
    if reasons:
        print(f"{name} is not ready:\n  " + "\n  ".join(reasons))
        return 1
    if mode == "check":
        print(f"{name} is ready. Nothing was measured and nothing was written.")
        return 0

    commit = committed()
    if commit is None:
        print("tracked files have uncommitted changes: the test is made once, from committed code. Nothing written.")
        return 1
    got = block_test.harness(x["frozen"], x["baa_lt"], x["target"], cfg, end)
    want, window = reference.committed_money(load_challenger_config(), x["target"].first_valid_index(), EVIDENCE_FIRST)
    if want is None or not block_test.harness_ok(got, want, x["tolerance"]):
        print(f"STOP: the frozen composite gives {got} on {x['source']}; the committed figures are {want} "
              f"(tolerance {x['tolerance']:.0%}). Nothing written.")
        return 1
    result = block_test.evaluate(x["frozen"], x["block"], x["baa_lt"], x["target"], cfg, test, end)
    before = text.count("\n## Block ")
    notes = [f"Written by `research/p14_bloomberg.py dev {name}` at commit `{commit}` on {pd.Timestamp.today():%Y-%m-%d}.",
             f"Development sample, {window}, outcomes to {end.date()}; money measured on `{cfg['target']}`; same yardstick, hold and timing of record as `research/09_six_month.md`.",
             f"Model panel from {x['source']}. Harness check: the frozen composite gives {got['phase_mean']}bp a year over the phases and "
             f"{got['first_of_month']}bp on the first-of-month schedule (committed {want['phase_mean']} and {want['first_of_month']}).",
             "First reading of each factor: " + ", ".join(f"{i} {d:%Y-%m}" for i, d in x["first"].items()) + ".",
             f"Candidate blocks run before this one: {before}. Six earlier challengers were scored on this sample (five on 2026-11-24, the neutral zone on 2026-11-26). "
             "In sample for every existing factor and sign; not a blind test."]
    if x["revised"]:
        notes.append(f"REVISED INPUT: {', '.join(x['revised'])} is used at its latest published values. They were changed after first publication, "
                     "so part of what this block read was not known at the time.")
    out = ([TITLE, "", "Each block is tested once, on the development sample only, under the rule in `config/bloomberg.yaml`. "
            "A pass puts the block to Jeff; it does not join the model by passing."] if not text else [])
    out += block_test.section(heading(name, block), block, result, notes)
    with report.open("a", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(out))
    print("\n".join(f"{c}: {r}: {'yes' if ok else 'no'}" for c, r, ok in result["checks"]))
    print(f"verdict: {'PASS' if result['passed'] else 'REJECTED'}\nappended to {test['report']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
