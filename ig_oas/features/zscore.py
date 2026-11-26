import pandas as pd


def trailing_z(raw: pd.Series, window: int, min_periods: int, clip: float) -> pd.Series:
    """Trailing rolling z-score including today, clipped to +/- clip. NaN until min_periods observations."""
    roll = raw.rolling(window, min_periods=min_periods)
    z = (raw - roll.mean()) / roll.std()
    return z.clip(-clip, clip)
