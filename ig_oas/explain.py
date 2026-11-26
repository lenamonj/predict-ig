"""Tables that take a reading apart: input by input, factor by factor, theme by theme, decision by decision.

Used by notebook/IG_score_details.ipynb. Nothing here changes the model: every number is the model's own
(`ig_oas.models.direction.run`) or is rebuilt from it the way the model builds it, so the tables can be checked
against the composite they explain.
"""
import numpy as np
import pandas as pd

from ig_oas.features.zscore import trailing_z
from ig_oas.models import score

STEP_TEXT = {"level": "level", "diff": "{n}-day change", "logdiff": "{n}-day log change", "rolling_mean": "{n}-day mean",
             "drawdown": "drop from the {n}-day high", "dma_gap": "{fast}-day average against the {slow}-day average"}
COMBINE_TEXT = {"single": "{0}", "spread": "{0} less {1}", "ratio": "{0} over {1}"}


def recipe(f: dict) -> str:
    """A factor's definition in words: how its inputs are combined, then each transform in order."""
    steps = [STEP_TEXT[s["op"]].format(**{k: v for k, v in s.items() if k != "op"}) for s in f["steps"]]
    return "; ".join([COMBINE_TEXT[f["combine"]].format(*f["inputs"]), *steps])


def input_table(panel: pd.DataFrame, status: pd.DataFrame, inputs: list[str], series_map: dict, asof: pd.Timestamp) -> pd.DataFrame:
    """One row per input: its source, its last observation, the lag rule and the value the model used on `asof`."""
    last = status.set_index("series")["last_obs"]
    source = status.set_index("series")["source"] if "source" in status else pd.Series({s: series_map[s]["source"] for s in inputs})   # where it came from on this run
    return pd.DataFrame({"source": [source[s] for s in inputs], "last observed": [last[s] for s in inputs],
                         "lag, days": [series_map[s]["lag_days"] for s in inputs], "value used": [panel.at[asof, s] for s in inputs]},
                        index=pd.Index(inputs, name="input"))


def factor_table(res: dict, asof: pd.Timestamp) -> pd.DataFrame:
    """One row per weighted factor on `asof`: the raw value, its z-score against its own trailing window, the sign,
    the pressure (z times sign; above zero is pressure for wider spreads), the weight, the factor's share of its theme
    and what it adds to the theme's raw reading. Shares are taken over the factors that have a value, as the model does."""
    lib, out = res["library"], res["out"]
    t = pd.DataFrame([{"theme": f["theme"], "theme name": lib["themes"][f["theme"]]["name"], "factor": f["id"], "name": f["name"],
                       "recipe": recipe(f), "raw": out["raw"].at[asof, f["id"]], "z": out["z"].at[asof, f["id"]], "sign": f["sign"],
                       "pressure": out["pressure"].at[asof, f["id"]], "weight": f["weight"]} for f in lib["factors"] if f["weight"] > 0])
    counted = t["weight"].where(t["pressure"].notna(), 0.0)
    t["share of theme"] = counted / counted.groupby(t["theme"]).transform("sum")
    t["adds to theme"] = t["pressure"] * t["share of theme"]
    return t.set_index("factor")


def theme_table(res: dict, asof: pd.Timestamp) -> pd.DataFrame:
    """One row per theme on `asof`: the raw reading (the weighted mean of its factors' pressures), its z-score against
    its own trailing window, and what the theme adds to the composite (its share times its z)."""
    lib, z = res["library"], res["theme_z"].loc[asof]
    weight = pd.Series({t: lib["themes"][t]["weight"] for t in z.index}, dtype=float)
    counted = weight.where(z.notna(), 0.0)
    return pd.DataFrame({"name": [lib["themes"][t]["name"] for t in z.index], "raw": res["theme_raw"].loc[asof], "z": z,
                         "share of composite": counted / counted.sum(), "adds to composite": z * counted / counted.sum()}).rename_axis("theme")


def rebuild_check(res: dict, asof: pd.Timestamp) -> dict:
    """The arithmetic of the two tables against the model: the largest gap between a theme's raw reading and the sum
    of its factors' contributions, and the composite rebuilt from the theme table beside the model's own."""
    factors, themes = factor_table(res, asof), theme_table(res, asof)
    return {"largest theme gap": float((factors.groupby("theme")["adds to theme"].sum() - themes["raw"]).abs().max()),
            "composite rebuilt": float(themes["adds to composite"].sum()), "composite": float(res["composite"].at[asof])}


def decision_table(composite: pd.Series, dates: pd.DatetimeIndex, hold: int, skip=()) -> pd.DataFrame:
    """Each decision date: the composite, the raw call (-1 above zero), the score after the minimum hold, whether the
    score changed that day, and whether the hold or a skipped decision kept the old score against the raw call."""
    sc = score.score_on(composite, dates, hold, skip)
    c = composite.reindex(sc.index)
    raw = np.where(c.to_numpy() > 0, -1, 1)
    return pd.DataFrame({"composite": c, "raw call": raw, "score": sc, "changed": sc.ne(sc.shift()) & sc.shift().notna(),
                         "held back": raw != sc.to_numpy()}).rename_axis("decision date")


def score_periods(sc: pd.Series, end: pd.Timestamp) -> pd.DataFrame:
    """Runs of the same score as rows (start, end, score). The last run ends at `end`."""
    first = sc[sc.ne(sc.shift())]
    return pd.DataFrame({"start": first.index, "end": [*first.index[1:], end], "score": first.to_numpy()})


def zscore_detail(raw: pd.Series, z_cfg: dict) -> pd.DataFrame:
    """A z-score taken apart: the value, its trailing mean and standard deviation, and the capped z the model uses."""
    roll = raw.rolling(z_cfg["window"], min_periods=z_cfg["min_periods"])
    return pd.DataFrame({"raw": raw, "mean": roll.mean(), "sd": roll.std(), "z": trailing_z(raw, z_cfg["window"], z_cfg["min_periods"], z_cfg["clip"])})
