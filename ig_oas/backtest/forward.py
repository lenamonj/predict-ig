"""The forward record from the freeze date, and the three tripwires that call for a written review by Jeff.
A tripwire never changes the score."""
import pandas as pd

from ig_oas.backtest import money


def _on_calendar(score: pd.Series, index: pd.DatetimeIndex) -> pd.Series:
    """Scores moved to the first trading date at or after their own date; dates past the calendar are dropped."""
    pos = index.searchsorted(score.index)
    keep = pos < len(index)
    out = pd.Series(score.to_numpy()[keep], index=index[pos[keep]])
    return out[~out.index.duplicated(keep="last")]


def record(model: pd.Series, submitted: pd.Series, oas: pd.Series, sd: float, delay: int, freeze: pd.Timestamp) -> dict:
    """Money since the freeze date for the model alone and for what was submitted. A submitted score takes effect at
    the close of its own date."""
    sent = money.pnl(_on_calendar(submitted, oas.index), oas, sd, 0).loc[freeze:].sum() if len(submitted) else 0.0
    return {"since": freeze, "model_only": float(money.pnl(model, oas, sd, delay).loc[freeze:].sum()), "as_submitted": float(sent),
            "months": max((oas.dropna().index[-1] - freeze).days, 0) / 30.4375}


def tripwires(model: pd.Series, oas: pd.Series, sd: float, delay: int, freeze: pd.Timestamp, crosscheck: pd.Series,
              call_loss_bp: float | None, today: pd.Timestamp) -> list[str]:
    fired = []
    model, oas = model.loc[:today], oas.loc[:today]
    calls = money.calls(model, oas, sd, delay)
    standing = calls.iloc[-1] if len(calls) and pd.isna(calls["end"].iloc[-1]) else None
    if call_loss_bp is not None and standing is not None and standing["money"] < call_loss_bp:
        fired.append("call loss")                      # the standing call, from its own start, has lost more than the threshold
    if (today - freeze).days >= 730:                   # silent until the forward record is 24 months long
        ref = money.displaced(model, oas, sd, delay, today - pd.DateOffset(months=24), today)
        if 1.0 - ref["share_at_or_above"] < 0.05:      # fewer than 5% of displaced paths did worse
            fired.append("24 months")
    last = model.index[-3:]
    against = crosscheck.reindex(last).fillna(0).to_numpy() * model.loc[last].to_numpy() < 0
    if len(last) == 3 and (last > freeze).all() and against.all():
        fired.append("cross-check")                    # opposite sign on three decision dates running since the freeze
    return fired
