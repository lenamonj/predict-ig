"""The factor composite: the library of config/factors.yaml on the composite's own spread series, with the binary call.

The configuration is the `composite` block of config/score.yaml. tests/test_score_config.py pins the result.
"""
import numpy as np
import pandas as pd

from ig_oas.config import load_factors
from ig_oas.scoring.scorecard import composite, compute_factors, theme_scores


def direction_library(cfg: dict) -> dict:
    """The factor library with TARGET resolved to the composite's spread series, any theme or factor named in the
    configuration at weight 0, and every remaining theme at the same weight."""
    lib = load_factors(cfg["target"])
    themes_off, factors_off = set(cfg["themes_off"]), set(cfg["factors_off"])
    for f in lib["factors"]:
        if f["theme"] in themes_off or f["id"] in factors_off:
            f["weight"] = 0
    for t, spec in lib["themes"].items():
        spec["weight"] = 0 if t in themes_off else cfg["theme_weight"]
    return lib


def binary_call(composite: pd.Series) -> pd.Series:
    """-1 (short IG) where the composite is above zero, +1 (long IG) at or below zero, NaN where the composite is NaN."""
    return pd.Series(np.where(composite > 0, -1.0, 1.0), index=composite.index).where(composite.notna())


def run(panel: pd.DataFrame, settings: dict, cfg: dict) -> dict:
    """Factors, themes, composite and binary call."""
    lib = direction_library(cfg)
    out = compute_factors(lib["factors"], panel, settings["zscore"])
    theme_raw, theme_z = theme_scores(out["pressure"], lib["factors"], lib["themes"], settings["zscore"])
    comp = composite(theme_z, lib["themes"])
    return {"library": lib, "out": out, "theme_raw": theme_raw, "theme_z": theme_z, "composite": comp, "call": binary_call(comp)}
