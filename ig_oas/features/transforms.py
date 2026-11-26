"""Transforms on daily panel series. Every window is trailing; nothing looks forward."""
import numpy as np
import pandas as pd


def level(s: pd.Series) -> pd.Series:
    return s


def diff(s: pd.Series, n: int) -> pd.Series:
    return s - s.shift(n)


def logdiff(s: pd.Series, n: int) -> pd.Series:
    return np.log(s) - np.log(s.shift(n))


def rolling_mean(s: pd.Series, n: int) -> pd.Series:
    return s.rolling(n, min_periods=n).mean()


def drawdown(s: pd.Series, n: int) -> pd.Series:
    """Percent below the trailing n-day high, as a positive number."""
    return 1 - s / s.rolling(n, min_periods=n).max()


def dma_gap(s: pd.Series, fast: int, slow: int) -> pd.Series:
    slow_ma = s.rolling(slow, min_periods=slow).mean()
    return (s.rolling(fast, min_periods=fast).mean() - slow_ma) / slow_ma


STEPS = {
    "level": level,
    "diff": diff,
    "logdiff": logdiff,
    "rolling_mean": rolling_mean,
    "drawdown": drawdown,
    "dma_gap": dma_gap,
}


def combine(op: str, inputs: list[pd.Series]) -> pd.Series:
    if op == "single":
        return inputs[0]
    if op == "spread":
        return inputs[0] - inputs[1]
    if op == "ratio":
        return inputs[0] / inputs[1]
    raise ValueError(f"unknown combine op {op}")


def apply_steps(s: pd.Series, steps: list[dict]) -> pd.Series:
    for step in steps:
        params = {k: v for k, v in step.items() if k != "op"}
        s = STEPS[step["op"]](s, **params)
    return s
