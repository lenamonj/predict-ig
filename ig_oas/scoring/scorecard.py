import numpy as np
import pandas as pd

from ig_oas.features import transforms
from ig_oas.features.zscore import trailing_z


def factor_raw(f: dict, panel: pd.DataFrame) -> pd.Series:
    """Raw factor series on the panel calendar; all missing when an input is not in the panel."""
    if any(s not in panel for s in f["inputs"]):
        return pd.Series(np.nan, index=panel.index)
    return transforms.apply_steps(transforms.combine(f["combine"], [panel[s] for s in f["inputs"]]), f["steps"])


def compute_factors(factors: list[dict], panel: pd.DataFrame, z_cfg: dict) -> dict:
    """Daily raw, z and pressure frames (columns = factor id)."""
    raw = pd.DataFrame({f["id"]: factor_raw(f, panel) for f in factors})
    z = pd.DataFrame({fid: trailing_z(raw[fid], z_cfg["window"], z_cfg["min_periods"], z_cfg["clip"]) for fid in raw})
    signs = pd.Series({f["id"]: f["sign"] for f in factors})
    return {"raw": raw, "z": z, "pressure": z * signs}


def theme_scores(pressure: pd.DataFrame, factors: list[dict], themes: dict, z_cfg: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Raw theme average (weights renormalized over available factors) and its re-standardized z."""
    raw, tz = {}, {}
    for t in themes:
        members = [f for f in factors if f["theme"] == t and f["weight"] > 0]
        if not members:
            continue
        p = pressure[[f["id"] for f in members]]
        w = pd.Series({f["id"]: f["weight"] for f in members})
        avail = p.notna()
        wsum = avail.mul(w).sum(axis=1)
        raw[t] = p.fillna(0).mul(w).sum(axis=1) / wsum.where(wsum > 0)
        tz[t] = trailing_z(raw[t], z_cfg["window"], z_cfg["min_periods"], z_cfg["clip"])
    return pd.DataFrame(raw), pd.DataFrame(tz)


def composite(theme_z: pd.DataFrame, themes: dict) -> pd.Series:
    """Weighted theme z, positive = wider pressure. Weights renormalize over themes with data."""
    w = pd.Series({t: themes[t]["weight"] for t in theme_z.columns})
    avail = theme_z.notna()
    wsum = avail.mul(w).sum(axis=1)
    return theme_z.fillna(0).mul(w).sum(axis=1) / wsum.where(wsum > 0)


def raw_inputs(f: dict, derived: dict) -> list[str]:
    """Factor inputs with derived panel columns expanded to the raw series behind them, through nested derived columns."""
    out = []
    for s in f["inputs"]:
        out += raw_inputs({"inputs": derived[s]["inputs"]}, derived) if s in derived else [s]
    return out
