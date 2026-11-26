"""Challengers to the frozen composite. Results: research/10_challenger.md.

c1: the composite with the valuation theme counted only when spreads are cheap.
c2: the theme readings of c1 with weights fitted walk-forward: a no-intercept logistic on the 63-day direction of the
target, coefficients at or above zero, shrunk toward equal weights. No probability and no level is used.
"""
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit

from ig_oas.models import direction
from ig_oas.models.score import decision_dates
from ig_oas.scoring.scorecard import composite, compute_factors, theme_scores


def one_sided(theme_z: pd.DataFrame, theme: str) -> pd.DataFrame:
    """Theme readings with `theme` capped at zero: positive (rich) readings count as zero."""
    out = theme_z.copy()
    out[theme] = out[theme].clip(upper=0.0)
    return out


def fit_weights(X: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Weights from a no-intercept logistic of y on X with every coefficient at or above zero, normalized to sum to
    one. Equal weights when every coefficient is zero."""
    k = X.shape[1]

    def loss(b: np.ndarray) -> tuple[float, np.ndarray]:
        z = X @ b
        return float(np.sum(np.logaddexp(0.0, z) - y * z)), X.T @ (expit(z) - y)

    res = minimize(loss, np.zeros(k), jac=True, method="L-BFGS-B", bounds=[(0.0, None)] * k)
    if not res.success:
        raise RuntimeError(f"weight fit did not converge: {res.message}")
    return res.x / res.x.sum() if res.x.sum() > 0 else np.full(k, 1.0 / k)


def weight_path(theme_z: pd.DataFrame, target: pd.Series, horizon: int, min_obs: int, shrink: float) -> pd.DataFrame:
    """Theme weights at each refit date (the first decision date of each calendar year). An observation is a
    first-of-month date with every theme present and a non-zero target change over the next `horizon` rows; it enters
    a fit only when that outcome is known on or before the refit date. Fewer than `min_obs`: equal weights."""
    index, k = theme_z.index, theme_z.shape[1]
    months = decision_dates(index)
    t = target.reindex(index)
    obs = theme_z.assign(_y=t.shift(-horizon) - t, _known=pd.Series(index, index=index).shift(-horizon)).loc[months].dropna()
    obs = obs[obs["_y"] != 0]
    equal = np.full(k, 1.0 / k)
    rows = {}
    for refit in months.to_series().groupby(months.year).head(1):
        train = obs[obs["_known"] <= refit]
        fitted = equal if len(train) < min_obs else fit_weights(train[theme_z.columns].to_numpy(), (train["_y"] > 0).to_numpy(dtype=float))
        rows[refit] = shrink * equal + (1.0 - shrink) * fitted
    return pd.DataFrame.from_dict(rows, orient="index", columns=theme_z.columns)


def weighted_composite(theme_z: pd.DataFrame, weights: pd.DataFrame) -> pd.Series:
    """Weighted theme readings with the weights in force on each date (latest refit on or before it), renormalized
    over the themes that have a reading."""
    w = weights.reindex(theme_z.index, method="ffill")[theme_z.columns].fillna(1.0 / theme_z.shape[1])
    wsum = (w * theme_z.notna()).sum(axis=1)
    return (theme_z.fillna(0.0) * w).sum(axis=1) / wsum.where(wsum > 0)


def with_factors(panel: pd.DataFrame, settings: dict, cfg_composite: dict, factors: list[dict], themes: dict) -> dict:
    """The frozen composite's library with extra factors and themes added, computed with the same machinery.
    With no extras this is the frozen composite. The panel must hold every input the extra factors name."""
    missing = sorted({s for f in factors for s in f["inputs"] if s not in panel})
    if missing:
        raise KeyError(f"panel has no column for {missing}")
    lib = direction.direction_library(cfg_composite)
    lib["factors"] = lib["factors"] + [dict(f) for f in factors]
    lib["themes"] = {**lib["themes"], **themes}
    out = compute_factors(lib["factors"], panel, settings["zscore"])
    _, theme_z = theme_scores(out["pressure"], lib["factors"], lib["themes"], settings["zscore"])
    return {"library": lib, "out": out, "theme_z": theme_z, "composite": composite(theme_z, lib["themes"])}


def build(theme_z: pd.DataFrame, themes: dict, target: pd.Series, cfg: dict) -> dict:
    """Both challenger composites and the weights of c2, from the frozen composite's theme readings."""
    tz = one_sided(theme_z, cfg["clip_theme"])
    weights = weight_path(tz, target, cfg["horizon"], cfg["min_obs"], cfg["shrink"])
    return {"c1": composite(tz, themes), "c2": weighted_composite(tz, weights), "weights": weights}
