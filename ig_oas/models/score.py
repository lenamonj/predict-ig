"""The score rule: decision dates, the minimum hold and the score path. No parameter of the rule is fitted or searched.

The neutral-zone functions at the end are a challenger with no vote: their thresholds come from config/challenger.yaml
(design: docs/model/neutral_zone_design.md)."""
from collections.abc import Iterable

import numpy as np
import pandas as pd


def decision_dates(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """First date of each calendar month present in the index."""
    return pd.DatetimeIndex(index.to_series().groupby(index.to_period("M")).head(1))


def phase_dates(index: pd.DatetimeIndex, first: pd.Timestamp, step: int, offset: int) -> pd.DatetimeIndex:
    """Every step-th row of the index, starting offset rows after the row of `first`."""
    return index[index.get_loc(first) + offset::step]


def hold_path(raw: np.ndarray, hold: int, frozen: np.ndarray | None = None) -> np.ndarray:
    """State path from raw states. A state that took effect at element j may change at j + hold at the earliest.
    Elements flagged frozen never change the state; the clock runs on through them."""
    state = raw.copy()
    since = 0
    for i in range(1, len(raw)):
        if raw[i] != state[i - 1] and i - since >= hold and not (frozen is not None and frozen[i]):
            state[i], since = raw[i], i
        else:
            state[i] = state[i - 1]
    return state


def score_on(composite: pd.Series, dates: pd.DatetimeIndex, hold: int, skip: Iterable[pd.Timestamp] = ()) -> pd.Series:
    """Score on each date: -1 where the composite is above zero, otherwise +1, held for at least `hold` dates.
    Dates with no composite are dropped. Dates in `skip` make no decision and keep the standing score."""
    c = composite.reindex(dates).dropna()
    frozen = c.index.isin(pd.DatetimeIndex(list(skip)))
    if frozen.all():                                                       # also true when there is no composite at all
        return pd.Series(dtype=int)
    c, frozen = c[np.argmax(~frozen):], frozen[np.argmax(~frozen):]       # no standing score before the first decision
    raw = np.where(c.to_numpy() > 0, -1, 1)
    return pd.Series(hold_path(raw, hold, frozen), index=c.index, dtype=int)


def band_states(values: np.ndarray, enter: float, leave: float) -> np.ndarray:
    """Three states from composite readings with a neutral zone: -1 above +enter, +1 below -enter, and once in a
    state it is kept until the composite comes back inside leave (-1 is kept while above +leave, +1 while below
    -leave). Otherwise 0. Starts from 0."""
    if not 0 <= leave <= enter:
        raise ValueError(f"need 0 <= leave <= enter, got leave {leave} and enter {enter}")
    out, state = np.empty(len(values), dtype=int), 0
    for i, c in enumerate(values):
        if c > enter:
            state = -1
        elif c < -enter:
            state = 1
        elif not ((state == -1 and c > leave) or (state == 1 and c < -leave)):
            state = 0
        out[i] = state
    return out


def band_score_on(composite: pd.Series, dates: pd.DatetimeIndex, hold: int, enter: float, leave: float,
                  skip: Iterable[pd.Timestamp] = ()) -> pd.Series:
    """The score with a neutral zone on each date: `band_states` on the composite of those dates, then the same
    minimum hold as the rule (any change of state, to or from 0, must stand for `hold` dates). Dates with no composite
    are dropped; dates in `skip` make no decision. With enter = leave = 0 this is `score_on`, except that a composite
    of exactly zero reads 0."""
    c = composite.reindex(dates).dropna()
    frozen = c.index.isin(pd.DatetimeIndex(list(skip)))
    if frozen.all():
        return pd.Series(dtype=int)
    c, frozen = c[np.argmax(~frozen):], frozen[np.argmax(~frozen):]
    return pd.Series(hold_path(band_states(c.to_numpy(), enter, leave), hold, frozen), index=c.index, dtype=int)
