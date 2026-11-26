"""Notebook rendering for notebook/IG_score_details.ipynb: header, scorecard, charts and reference tables.

One convention throughout: green is +1, red is
-1, a diamond is the same item 63 trading days earlier, and every chart carries its as-of date. Nothing here changes
the model or writes a record: every number is the model's own or is rebuilt from it the way the model builds it.

Statistics that were not part of the evidence (outcome buckets, the displaced score path, the decision-day phases) are
computed on the development sample only. The second look at 2020 onward was spent once and is not scored again here.
"""
import html
from dataclasses import dataclass

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from ig_oas import candidates, daily, explain
from ig_oas.backtest import band_study as band_study_mod
from ig_oas.backtest import money
from ig_oas.config import ROOT, load_bloomberg_config, load_challenger_config, load_factor_labels, load_score_config, load_series_map, load_settings
from ig_oas.data import bbg_store
from ig_oas.models import crosscheck, score
from ig_oas.scoring.scorecard import raw_inputs

SCORE_TEXT = {1: "+1 TIGHTER", 0: "0 NEUTRAL", -1: "-1 WIDER"}
SCORE_COLOR = {1: "#1a7f37", 0: "#57606a", -1: "#cf222e"}
BLUE, INK, MUTED, GREY, GOLD = "#0969da", "#24292f", "#57606a", "#8c959f", "#bf8700"
LAYOUT = dict(template="plotly_white", legend=dict(orientation="v", x=1.02, y=1, xanchor="left"), margin=dict(r=160))
START = pd.Timestamp("1997-05-01")           # first date of the evidence (research/09_six_month.md)
SECOND_LOOK_END = pd.Timestamp("2026-11-06")  # last date of the single second look
LOOKBACK = 63                                # 3 months of trading days, for the diamonds
HORIZON = 126                                # 6 months of trading days
MODEL, ALWAYS, TREND = "Following the model", "Always +1 (benchmark)", "Trend only (benchmark)"


@dataclass(frozen=True)
class View:
    """One pull and the reading built from it: everything the notebook displays."""
    cfg: dict
    settings: dict
    series_map: dict
    panel: pd.DataFrame
    status: pd.DataFrame
    res: dict
    target: pd.Series
    inputs: list[str]
    r: dict
    run_ts: pd.Timestamp
    start: pd.Timestamp = START

    @property
    def asof(self) -> pd.Timestamp:
        return self.r["asof"]

    @property
    def comp(self) -> pd.Series:
        return self.res["composite"].loc[:self.asof]

    @property
    def model(self) -> pd.Series:
        """The model score on each decision date."""
        return self.r["model"]

    @property
    def oas(self) -> pd.Series:
        """Index OAS in percent on the calendar, to the reading date."""
        return self.target.loc[:self.asof]

    @property
    def bp(self) -> pd.Series:
        return self.oas.dropna() * 100.0

    @property
    def first(self) -> pd.Timestamp:
        """First date of the history charts: the evidence start, or later where the index or the score begins later."""
        return max(self.start, self.model.index[0], self.bp.index[0])

    @property
    def has_development(self) -> bool:
        """Whether this machine holds the index from the start of the development sample."""
        return self.first == self.start and self.start < pd.Timestamp(self.cfg["dev_end"])


def load(today: pd.Timestamp | None = None) -> View:
    """The same pull and the same reading as scripts/score_today.py, without its logging."""
    cfg, settings, series_map = load_score_config(), load_settings(), load_series_map()
    d = daily.read(cfg, settings, series_map, today if today is not None else pd.Timestamp.today().normalize())
    start = max(START, d["target"].first_valid_index())      # where the index begins later than the evidence, the history shown begins there
    return View(cfg, settings, series_map, d["panel"], d["status"], d["res"], d["target"], d["inputs"], d["reading"], pd.Timestamp.now().floor("min"), start=start)


def _asof(v: View) -> str:
    return f"{v.asof:%Y-%m-%d}"


def _live(v: View) -> list[dict]:
    return [f for f in v.res["library"]["factors"] if f["weight"] > 0]


def _theme_names(v: View) -> dict[str, str]:
    return {t: spec["name"] for t, spec in v.res["library"]["themes"].items()}


def _past(v: View) -> pd.Timestamp:
    return v.comp.index[-1 - LOOKBACK]


def next_change(v: View) -> str:
    """What the next decision date can do to the score, in words."""
    r = v.r
    s, raw, when = r["model_score"], r["raw_call"], f"next decision {r['next_decision']:%Y-%m-%d}"
    if not r["change_allowed_next"]:
        return f"{when}: no change is allowed yet (a score stands for at least {v.cfg['hold']} decision dates)"
    if raw != s:
        return f"{when}: the raw call is already {raw:+d}, so the score changes if the composite is still {'above' if raw < 0 else 'at or below'} zero"
    return f"{when}: a change to {-s:+d} needs the composite {'at or below' if s < 0 else 'above'} zero, a move of {-r['composite']:+.2f}"


def rules(v: View) -> dict[str, pd.Series]:
    """Score paths on the model's decision dates: the model, a permanent overweight, and the index's own 63-day trend
    under the same monthly decision and hold."""
    m, t = v.model, v.oas.dropna()
    mom = crosscheck.trend(t, v.cfg["trend_window"]).reindex(m.index).dropna()
    trend = pd.Series(score.hold_path(crosscheck.raw_trend(mom.to_numpy()), v.cfg["hold"]), index=mom.index, dtype=int)
    return {MODEL: m, ALWAYS: pd.Series(1, index=m.index, dtype=int), TREND: trend}


def _evidence_path(v: View, sc: pd.Series) -> pd.Series:
    """A score path from the first date the index has a trend, where every path of research/09_six_month.md starts."""
    return sc.loc[crosscheck.trend(v.oas.dropna(), v.cfg["trend_window"]).first_valid_index():]


def _pnl(v: View, sc: pd.Series) -> pd.Series:
    return money.pnl(sc, v.oas, v.cfg["spread_duration"], v.cfg["delay"])


def _shade(fig: go.Figure, v: View, opacity: float) -> None:
    for p in explain.score_periods(v.model.loc[v.first:], v.asof).itertuples():
        fig.add_vrect(x0=p.start, x1=p.end, fillcolor=SCORE_COLOR[int(p.score)], opacity=opacity, line_width=0, layer="below")


def _note_figure(title: str, text: str) -> go.Figure:
    """A chart that cannot be drawn on this machine, saying why."""
    fig = go.Figure()
    fig.add_annotation(text=text, xref="paper", yref="paper", x=0.5, y=0.5, showarrow=False, font=dict(size=14, color=MUTED))
    fig.update_layout(title=title, height=220, template="plotly_white", xaxis=dict(visible=False), yaxis=dict(visible=False))
    return fig


def _needs_history(v: View) -> str:
    return (f"Needs the index from {v.start:%Y-%m}: the target history on this machine begins on {v.bp.index[0]:%Y-%m-%d}, "
            "so the development sample cannot be scored here.")


# ---------- section 1: header ----------

def header_html(v: View) -> str:
    r = v.r
    sh, fw = r["shadow"], r["forward"]

    def tile(title: str, value: int | None, lines: list[str]) -> str:
        big = "nothing recorded" if value is None else SCORE_TEXT[value]
        color = SCORE_COLOR[0 if value is None else value]
        return (f'<div style="display:inline-block;margin-right:40px;vertical-align:top">'
                f'<div style="font-size:14px;color:{MUTED}">{title}</div>'
                f'<div style="font-size:{40 if title == "Model score" else 26}px;font-weight:700;color:{color}">{big}</div>'
                + "".join(f"<div>{line}</div>" for line in lines) + "</div>")

    tiles = tile("Model score", r["model_score"], [f"composite <b>{r['composite']:+.2f}</b> (raw call {r['raw_call']:+d})", f"since {r['model_since']:%Y-%m-%d}"])
    tiles += tile("As submitted", r["submitted_score"], [f"since {r['submitted_since']:%Y-%m-%d}"] if r["submitted_since"] is not None else [])
    if sh is not None:
        tiles += tile("Shadow schedule (no vote)", sh["score"], [f"since {sh['since']:%Y-%m-%d}"])

    z = v.res["out"]["z"][[f["id"] for f in _live(v)]].loc[:v.asof]
    dz = (z.iloc[-1] - z.iloc[-2]).dropna()
    movers = dz[dz.abs() > 0.5]
    names = {f["id"]: f["name"] for f in _live(v)}
    change = (f"<p><b>Since the previous trading day ({z.index[-2]:%Y-%m-%d}):</b> composite {v.comp.iloc[-2]:+.2f} &rarr; {v.comp.iloc[-1]:+.2f}. "
              "z moves &gt; 0.5: " + (", ".join(f"{i} {names[i]} ({d:+.2f})" for i, d in movers.items()) or "none") + "</p>")

    warn = ""
    if r["tripwires"]:
        warn += ('<div style="border-left:4px solid #cf222e;padding:6px 10px;background:#ffebe9;margin:8px 0">'
                 f"<b>Tripwires firing (each calls for a written review):</b> {html.escape(', '.join(r['tripwires']))}</div>")
    for sid, note in r["notes"].items():
        warn += (f'<div style="border-left:4px solid {GOLD};padding:6px 10px;background:#fff8c5;margin:8px 0">'
                 f"<b>Input note, {html.escape(sid)}:</b> {html.escape(note)}</div>")
    for day, state, sid in r["pending"]:
        text = f"waiting for {sid}" if state == "pending" else f"{sid} did not arrive in time, so the model makes no change that month"
        warn += (f'<div style="border-left:4px solid {GOLD};padding:6px 10px;background:#fff8c5;margin:8px 0">'
                 f"<b>Decision of {day:%Y-%m-%d} is {state}:</b> {html.escape(text)}</div>")

    last = r["inputs"]["last_obs"]
    target = f"{r['target_asof']:%Y-%m-%d}" if r["target_asof"] is not None else "n/a"
    record = (f"<p><b>Forward record since {fw['since']:%Y-%m-%d}:</b> model only {fw['model_only']:+.0f}bp, as submitted {fw['as_submitted']:+.0f}bp. "
              "<b>Tripwires:</b> " + (", ".join(r["tripwires"]) or "none") + "</p>") if fw is not None else ""
    return (
        f'<h2 style="margin-bottom:4px">Six-month IG score</h2>'
        f'<div style="color:{MUTED}">Run {v.run_ts:%Y-%m-%d %H:%M} | reading for {_asof(v)} | cross-check: <b>{r["crosscheck"]}</b> (no vote)</div>'
        f"<div style='margin:12px 0'>{tiles}</div><p>{next_change(v)}.</p>{change}{warn}{record}"
        f"<p><b>Data status:</b> {int(r['inputs']['complete'].sum())} of {len(r['inputs'])} inputs in for {_asof(v)}; "
        f"last observed between {last.min():%Y-%m-%d} and {last.max():%Y-%m-%d}. <b>Index OAS observed to:</b> {target}</p>"
    )


# ---------- section 2: the call against the index ----------

def fig_oas_signal(v: View) -> go.Figure:
    """The index OAS since the first score, shaded by the model score in force: green = +1 (tighter), red = -1 (wider)."""
    bp = v.bp.loc[v.first:]
    fig = go.Figure()
    _shade(fig, v, 0.18)
    fig.add_trace(go.Scatter(x=bp.index, y=bp, name="index OAS", line=dict(color=INK, width=1.4)))
    in_force = v.model.reindex(v.comp.index, method="ffill").loc[v.first:]
    share = in_force.value_counts(normalize=True)
    for s, name in ((1, "score +1: expect spreads tighter"), (-1, "score -1: expect spreads wider")):
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(color=SCORE_COLOR[s], symbol="square", size=12, opacity=0.5),
                                 name=f"{name}, {share.get(s, 0):.0%} of days"))
    fig.update_layout(title=f"Index OAS with the model score shaded, {v.first:%Y} to date, as of {_asof(v)}", yaxis_title="index OAS, bp", height=480, **LAYOUT)
    return fig


# ---------- section 3: what is driving the composite ----------

def theme_terms(v: View, date: pd.Timestamp) -> pd.Series:
    """The composite on `date` as one term per theme: the theme's z-score times its share. They sum to the composite."""
    return explain.theme_table(v.res, date)["adds to composite"]


def factor_terms(v: View, date: pd.Timestamp) -> tuple[pd.Series, float]:
    """The composite on `date` as one term per factor, and the constant that completes it. A theme's z-score is its
    weighted factor pressure less its own trailing mean, over its trailing standard deviation, so each factor's term is
    its share of the theme's pressure over that standard deviation, times the theme's share of the composite. The
    constant is what the themes' trailing means take off (and the cap, where a theme z-score is at plus or minus 3)."""
    f, t, z = explain.factor_table(v.res, date), explain.theme_table(v.res, date), v.settings["zscore"]
    sd = v.res["theme_raw"].loc[:date].tail(z["window"]).std()
    terms = f["adds to theme"] / f["theme"].map(sd) * f["theme"].map(t["share of composite"])
    return terms, float(v.res["composite"].at[date] - terms.sum())


def _breakdown_figure(today: pd.Series, past: pd.Series, labels: list[str], past_date: pd.Timestamp, title: str, note: str) -> go.Figure:
    """Horizontal bars of today's terms (red = toward wider spreads) with a diamond at the same item on `past_date`."""
    colors = [SCORE_COLOR[-1] if x > 0 else SCORE_COLOR[1] for x in today]
    fig = go.Figure(go.Bar(x=today, y=labels, orientation="h", name="today", marker=dict(color=colors), showlegend=False))
    fig.add_trace(go.Scatter(x=past, y=labels, mode="markers", name=f"3 months ago ({past_date:%Y-%m-%d})",
                             marker=dict(symbol="diamond", size=10, color=INK, line=dict(color="white", width=1))))
    for score_side, name in ((-1, "today: toward wider"), (1, "today: toward tighter")):   # the bars carry two colours, so the legend names both
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=name, marker=dict(symbol="square", size=12, color=SCORE_COLOR[score_side])))
    fig.update_layout(title=title, height=max(380, 22 * len(labels) + 200), template="plotly_white", margin=dict(l=320, b=130),
                      xaxis_title="contribution to the composite", legend=dict(orientation="h", x=1, xanchor="right", y=1.0, yanchor="bottom"))
    # fixed pixel offset below the plot so the note clears the axis title at any chart height
    fig.add_annotation(text=note, xref="paper", yref="paper", x=0, y=0, yshift=-58, showarrow=False, align="left", yanchor="top")
    return fig


def fig_theme_breakdown(v: View) -> go.Figure:
    """Today's composite split exactly into one term per theme."""
    past_date, names = _past(v), _theme_names(v)
    today = theme_terms(v, v.asof).sort_values()
    past = theme_terms(v, past_date).reindex(today.index)
    share = explain.theme_table(v.res, v.asof)["share of composite"]
    labels = [f"{t} {names[t]} (share {share[t]:.0%})" for t in today.index]
    note = (f"Theme terms sum to {today.sum():+.2f}, which is the composite (3 months ago: {v.comp.at[past_date]:+.2f}).<br>"
            "The composite is the plain average of the theme z-scores, so there is no constant term.")
    return _breakdown_figure(today, past, labels, past_date, f"Today's composite by theme (red = toward wider spreads), as of {_asof(v)}", note)


def fig_factor_breakdown(v: View) -> go.Figure:
    """Today's composite split exactly into one term per factor plus one constant."""
    past_date = _past(v)
    today, k = factor_terms(v, v.asof)
    past, _ = factor_terms(v, past_date)
    today = today.sort_values()
    f = explain.factor_table(v.res, v.asof)
    plain = load_factor_labels()                         # the code, then the plain name the README's factor table uses
    labels = [f"{i}  {plain.get(i, f.at[i, 'name'])}" for i in today.index]
    note = (f"The bars add up to {today.sum():+.2f}. Measuring each theme against its own 10-year average adds {k:+.2f},<br>"
            f"which gives the composite: {v.comp.iloc[-1]:+.2f} (3 months ago: {v.comp.at[past_date]:+.2f}).")
    return _breakdown_figure(today, past.reindex(today.index), labels, past_date,
                             f"Today's composite by factor (red = toward wider spreads), as of {_asof(v)}", note)


def fig_theme_heatmap(v: View, years: int = 3) -> go.Figure:
    """Theme z by week (heat map) with the composite above it."""
    start, names = v.asof - pd.DateOffset(years=years), _theme_names(v)
    tz = v.res["theme_z"].loc[start:v.asof].resample("W-FRI").last()
    comp = v.comp.loc[start:].resample("W-FRI").last()
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.3, 0.7], vertical_spacing=0.04)
    fig.add_trace(go.Scatter(x=comp.index, y=comp, name="composite", line=dict(color=BLUE)), row=1, col=1)
    fig.add_hline(y=0, line_color=GREY, line_width=1, row=1, col=1)
    fig.add_trace(go.Heatmap(z=tz.T.to_numpy(), x=tz.index, y=[f"{t} {names[t]}" for t in tz.columns], zmid=0, zmin=-3, zmax=3, colorscale="RdBu",
                             reversescale=True, colorbar=dict(title="theme z", y=0.35, len=0.7)), row=2, col=1)
    fig.update_layout(title=f"Theme z by week and the composite, last {years}y, as of {_asof(v)}",
                      height=520, template="plotly_white", showlegend=False, margin=dict(l=240))
    fig.update_yaxes(title_text="composite", row=1, col=1)
    fig.update_yaxes(autorange="reversed", row=2, col=1)
    return fig


# ---------- section 4: where the composite sits ----------

def fig_composite(v: View) -> go.Figure:
    """The composite (left axis) and the index OAS (right axis), shaded by the model score."""
    comp, bp = v.comp.loc[v.first:], v.bp.loc[v.first:]
    fig = go.Figure()
    _shade(fig, v, 0.12)
    fig.add_trace(go.Scatter(x=comp.index, y=comp, name="composite (lhs)", line=dict(color=BLUE)))
    fig.add_trace(go.Scatter(x=bp.index, y=bp, name="index OAS, bp (rhs)", yaxis="y2", line=dict(color=INK, width=1.2)))
    fig.add_hline(y=0, line_dash="dash", line_color=MUTED, line_width=1)
    fig.add_trace(go.Scatter(x=[None], y=[None], mode="lines", line=dict(dash="dash", color=MUTED), name="zero: the raw call turns here"))
    for s, name in ((1, "score +1 (tighter)"), (-1, "score -1 (wider)")):
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", marker=dict(color=SCORE_COLOR[s], symbol="square", opacity=0.4), name=name))
    fig.update_layout(title=f"Composite, model score and index OAS since {v.first:%Y}, as of {_asof(v)}", yaxis_title="composite (+ = spreads wider)",
                      yaxis2=dict(title="index OAS, bp", overlaying="y", side="right", showgrid=False), **LAYOUT)
    fig.update_layout(legend_x=1.12)
    return fig


INDEX_NAMES = {"BAMLC0A0CM": "ICE BofA US Corporate Index OAS", "LUACOAS": "Bloomberg US Agg Corporate Index OAS"}


def fig_call_vs_index(v: View) -> go.Figure:
    """The model's call against what the index did, in two panels on one time axis: the index OAS on top (log scale,
    so a move from 100 to 150 looks like one from 200 to 300) and the composite that sets the call below it. The
    score in force is shaded behind both: green = +1 (tighter expected), red = -1 (wider expected)."""
    comp, bp = v.comp.loc[v.first:], v.bp.loc[v.first:]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.66, 0.34], vertical_spacing=0.045)
    fig.add_trace(go.Scatter(x=bp.index, y=bp, name="index OAS, bp", line=dict(color=INK, width=1.7)), row=1, col=1)
    fig.add_trace(go.Scatter(x=comp.index, y=comp, name="composite", line=dict(color=GREY, width=1.2)), row=2, col=1)
    for p in explain.score_periods(v.model.loc[v.first:], v.asof).itertuples():      # after the lines: a panel with no trace gets no shading
        fig.add_vrect(x0=p.start, x1=p.end, fillcolor=SCORE_COLOR[int(p.score)], opacity=0.13, line_width=0, layer="below", row="all", col=1)
    fig.add_hline(y=0, line_dash="dash", line_color=MUTED, line_width=1, row=2, col=1)
    ticks = [t for t in (50, 75, 100, 150, 200, 300, 400, 600, 800) if bp.min() * 0.9 <= t <= bp.max() * 1.1]
    fig.update_yaxes(type="log", tickvals=ticks, ticktext=[str(t) for t in ticks], title_text="index OAS, bp (log scale)", row=1, col=1)
    fig.update_yaxes(title_text="composite", zeroline=False, row=2, col=1)
    key = (f"<span style='color:{SCORE_COLOR[1]}'>{chr(0x25A0)}</span> score +1: spreads expected tighter   "
           f"<span style='color:{SCORE_COLOR[-1]}'>{chr(0x25A0)}</span> score -1: spreads expected wider")
    fig.update_layout(title=dict(text=f"<b>The model's call against the index spread, {v.first:%Y} to {_asof(v)}</b><br>"
                                      f"<span style='font-size:0.8em;color:{MUTED}'>Top: {INDEX_NAMES.get(v.cfg.get('target'), 'US corporate index OAS')}. Bottom: the composite that sets the call; "
                                      f"above zero is pressure for wider spreads.</span><br><span style='font-size:0.8em'>{key}</span>",
                                 x=0, xref="container", xanchor="left", y=1, yref="container", yanchor="top", pad=dict(t=26, l=16)),
                      template="plotly_white", showlegend=False, height=640, margin=dict(t=120, b=40, l=70, r=24))
    return fig


def fig_band_position(v: View) -> go.Figure:
    """Today's composite on the decision scale, with both zones labelled and the move over the last 3 months."""
    now, then, s = float(v.comp.iloc[-1]), float(v.comp.at[_past(v)]), v.r["model_score"]
    lim = min(3.0, round(max(1.5, abs(now), abs(then)) + 0.3, 1))
    fig = go.Figure()
    for x0, x1, zone, label in ((-lim, 0, 1, "raw call +1 (tighter)"), (0, lim, -1, "raw call -1 (wider)")):
        fig.add_shape(type="rect", x0=x0, x1=x1, y0=0, y1=1, fillcolor=SCORE_COLOR[zone], opacity=0.25, line_width=0, layer="below")
        fig.add_annotation(x=(x0 + x1) / 2, y=0.86, text=label, showarrow=False, yanchor="middle", font=dict(size=11, color=INK))
    fig.add_annotation(x=now, y=0.45, ax=then, ay=0.45, xref="x", yref="y", axref="x", ayref="y", showarrow=True, arrowhead=2, arrowsize=1.2,
                       arrowwidth=2, arrowcolor=MUTED, standoff=10, text="")
    fig.add_trace(go.Scatter(x=[now], y=[0.45], mode="markers+text", text=[f"<b>{now:+.2f}</b>"], textposition="bottom center",
                             marker=dict(size=20, color=SCORE_COLOR[s], line=dict(color="white", width=2)), name="today (colour = model score)"))
    fig.add_trace(go.Scatter(x=[then], y=[0.45], mode="markers", name="3 months ago",
                             marker=dict(symbol="diamond", size=12, color=INK, line=dict(color="white", width=1.5))))
    fig.add_annotation(xref="paper", yref="paper", x=0, y=1.0, yshift=8, xanchor="left", yanchor="bottom", showarrow=False, font=dict(size=12),
                       align="left", text=f"<b>Model score {SCORE_TEXT[s]}</b>   composite {now:+.2f} (3 months ago {then:+.2f})<br>{next_change(v)}")
    fig.update_yaxes(range=[0, 1], showticklabels=False, showgrid=False, zeroline=False)
    fig.update_xaxes(range=[-lim, lim], dtick=0.25, tickformat="+.2f", showgrid=False, title_text="composite  (negative = factors point to tighter spreads)")
    fig.update_layout(title=f"Where today's composite sits on the decision scale, as of {_asof(v)}", height=380, template="plotly_white",
                      margin=dict(t=130, b=130), legend=dict(orientation="h", x=0, y=-0.85, yanchor="top"))
    return fig


# Fixed-width buckets around zero, the model's only threshold: 0.25 wide inside +/-1, 0.5 wide out to +/-2, open beyond.
OUTCOME_EDGES = (-2.0, -1.5, -1.0, -0.75, -0.5, -0.25, 0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0)
THIN_BUCKET_DAYS = 120  # fewer days than this is less than one independent 6-month outcome


def outcome_pairs(v: View) -> pd.DataFrame:
    """Each day's composite beside the change in the index OAS over the next 6 months, in bp, for outcomes that end
    inside the development sample."""
    bp = v.bp
    ends = pd.Series(bp.index, index=bp.index).shift(-HORIZON)
    dy = (bp.shift(-HORIZON) - bp)[ends <= pd.Timestamp(v.cfg["dev_end"])]
    return pd.concat([v.comp.rename("c"), dy.rename("dy")], axis=1).loc[v.first:].dropna()


def outcome_buckets(pairs: pd.DataFrame, today: float, edges=OUTCOME_EDGES) -> tuple[pd.DataFrame, int, pd.DataFrame]:
    """Percentiles of the outcome per composite bucket, the bucket holding today's reading, and the rows with their
    bucket. Buckets with no days are dropped."""
    bins = [-np.inf, *edges, np.inf]
    names = [f"below<br>{edges[0]:+.2f}"] + [f"{a:+.2f}<br>to {b:+.2f}" for a, b in zip(edges[:-1], edges[1:])] + [f"above<br>{edges[-1]:+.2f}"]
    pairs = pairs.assign(bucket=pd.cut(pairs["c"], bins, labels=False))
    g = pairs.groupby("bucket")
    table = pd.DataFrame({"label": [names[b] for b in g.size().index], "n": g.size(),
                          **{f"p{int(q * 100)}": g["dy"].quantile(q) for q in (0.25, 0.50, 0.75)},
                          "share_up": g["dy"].apply(lambda s: (s > 0).mean())})
    return table, int(pd.cut([today], bins, labels=False)[0]), pairs


def fig_conditional_outcomes(v: View) -> go.Figure:
    """What the index OAS did over the next 6 months, grouped by how strong the composite reading was."""
    end = pd.Timestamp(v.cfg["dev_end"])
    title = f"Next 6 months of index OAS by composite reading, {v.start:%Y} to {end:%Y}, as of {_asof(v)}"
    if not v.has_development:
        return _note_figure(title, _needs_history(v))
    today = float(v.comp.iloc[-1])
    t, d, pairs = outcome_buckets(outcome_pairs(v), today)
    labels = [f"{r.label}<br>n={int(r.n):,}" for r in t.itertuples()]
    fig = go.Figure()
    for (b, r), label in zip(t.iterrows(), labels):
        color = GOLD if b == d else BLUE
        y = pairs.loc[pairs["bucket"] == b, "dy"]
        fig.add_trace(go.Box(y=y, x=[label] * len(y), name=label, boxpoints=False, marker_color=color, fillcolor=color,
                             line=dict(color=color, width=1.5), opacity=0.25 if r.n < THIN_BUCKET_DAYS else 0.6, showlegend=False))
    fig.add_trace(go.Scatter(x=labels, y=t["p50"], mode="lines+markers", name="median outcome (joined)",
                             line=dict(color=SCORE_COLOR[-1], width=2.5), marker=dict(color=SCORE_COLOR[-1], size=7)))
    fig.add_hline(y=0, line_color=INK, line_width=1)
    if d in t.index:
        r = t.loc[d]
        fig.add_annotation(x=labels[t.index.get_loc(d)], y=1.0, yref="paper", yanchor="bottom", showarrow=False,
                           font=dict(color="#9a6700", size=12), text=f"<b>today ({today:+.2f})</b>")
        summary = (f"<b>Readings like today's</b> ({r.label.replace('<br>', ' ')}, {int(r.n):,} days): over the next 6 months the index OAS<br>"
                   f"changed by a median of <b>{r.p50:+.0f} bp</b>; the middle half of outcomes ran from {r.p25:+.0f} to {r.p75:+.0f} bp, "
                   f"and spreads widened {r.share_up:.0%} of the time.<br>Faded boxes have fewer than {THIN_BUCKET_DAYS} days: read them with caution.")
        fig.add_annotation(text=summary, xref="paper", yref="paper", x=0, y=0, yshift=-112, showarrow=False, align="left", yanchor="top")
    fig.update_layout(title=title, height=650, template="plotly_white", margin=dict(t=120, b=190, r=40),
                      xaxis=dict(categoryorder="array", categoryarray=labels, tickangle=0,
                                 title=dict(text="composite bucket: factors point tighter  <  >  factors point wider", standoff=12)),
                      yaxis_title="change in index OAS over the next 6 months, bp", legend=dict(orientation="h", x=0, y=1.07, yanchor="bottom"))
    return fig


def fig_entry_paths(v: View) -> go.Figure:
    """The index OAS path in the 6 months after every change of the model score, from the day the score takes effect."""
    bp, m = v.bp, v.model.loc[v.first:]
    entries = m[m.ne(m.shift())]
    counts = {s: int((entries == s).sum()) for s in (1, -1)}
    fig = make_subplots(rows=1, cols=2, shared_yaxes=True, subplot_titles=(
        f"after +1 ({counts[1]} calls): want spreads lower", f"after -1 ({counts[-1]} calls): want spreads higher"))
    for col, side in ((1, 1), (2, -1)):
        paths = []
        for d in entries[entries == side].index:
            i = bp.index.searchsorted(d) + v.cfg["delay"]
            path = (bp.iloc[i:i + HORIZON + 1] - bp.iloc[i]).to_numpy() if i < len(bp) else np.array([])
            paths.append(path)
            fig.add_trace(go.Scatter(x=list(range(len(path))), y=path, mode="lines", line=dict(color=SCORE_COLOR[side], width=1), opacity=0.25,
                                     showlegend=False, hovertext=f"decided {d:%Y-%m-%d}", hoverinfo="text+y"), row=1, col=col)
        full = [p for p in paths if len(p) == HORIZON + 1]
        if full:
            med = pd.DataFrame(full).median()
            fig.add_trace(go.Scatter(x=med.index, y=med, mode="lines", line=dict(color=INK, width=3),
                                     name="median path (completed 6m windows)", showlegend=col == 1), row=1, col=col)
            end = pd.Series([p[-1] for p in full])
            right = float((end < 0).mean() if side == 1 else (end > 0).mean())
            # positioned in figure ("paper") coordinates from the panel's x-domain: axis-domain references are not
            # supported by every notebook renderer (VS Code drops them silently)
            x0 = fig.layout["xaxis" if col == 1 else f"xaxis{col}"].domain[0]
            fig.add_annotation(xref="paper", yref="paper", x=x0 + 0.01, y=0.99, xanchor="left", yanchor="top", showarrow=False, align="left",
                               bgcolor="white", bordercolor=SCORE_COLOR[side], borderwidth=2, borderpad=6,
                               text=f"<b>Right direction: {right:.0%} of the time</b><br>{len(full)} completed calls; median 6m move {end.median():+.0f} bp")
        fig.add_hline(y=0, line_color=GREY, line_width=1, row=1, col=col)
    fig.update_layout(title=f"Index OAS in the 6 months after each new score (since {v.first:%Y}), as of {_asof(v)}",
                      height=500, template="plotly_white", legend=dict(orientation="h", x=0, y=-0.2, yanchor="top"))
    fig.update_xaxes(title_text="trading days after the score took effect")
    fig.update_yaxes(title_text="change in index OAS, bp", col=1)
    return fig


# ---------- section 5: scorecard ----------

SCORECARD_HEADERS = {
    "factor": "Factor", "value": "Today's value", "observed": "Inputs last observed", "z": "Z-score vs 10y history",
    "z_chg_1m": "Z-score change, last month", "sign": "Sign", "pressure": "Pressure on spreads (red = wider)",
    "weight": "Weight in theme", "push": "Share of theme push", "recipe": "How it is built", "source": "Data source",
}
THEME_HEADERS = {"name": "Theme", "raw": "Average factor pressure", "z": "Theme z-score", "share of composite": "Share of composite",
                 "adds to composite": "Adds to composite"}


def scorecard_table(v: View) -> pd.DataFrame:
    """Factor rows grouped by theme and sorted by the size of their push, with a subtotal row per theme."""
    f, names = explain.factor_table(v.res, v.asof), _theme_names(v)
    z = v.res["out"]["z"].loc[:v.asof]
    last = pd.to_datetime(v.status.set_index("series")["last_obs"])
    raw = {spec["id"]: raw_inputs(spec, v.settings["derived"]) for spec in _live(v)}
    source = v.status.set_index("series")["source"] if "source" in v.status else pd.Series({s: spec["source"] for s, spec in v.series_map.items()})
    card = pd.DataFrame({"factor": f["name"], "theme": f["theme"], "value": f["raw"], "observed": [last[raw[i]].min() for i in f.index],
                         "z": f["z"], "z_chg_1m": [z[i].iloc[-1] - z[i].iloc[-22] for i in f.index], "sign": f["sign"].map({1: "+", -1: "-"}),
                         "pressure": f["pressure"], "weight": f["weight"], "push": f["adds to theme"], "recipe": f["recipe"],
                         "source": [", ".join(sorted({source[s] for s in raw[i]})) for i in f.index]})
    blocks = []
    for theme in sorted(card["theme"].unique()):
        rows = card[card["theme"] == theme].sort_values("push", key=abs, ascending=False)
        sub = pd.DataFrame([{"factor": f"{theme} theme: {names[theme]}", "theme": theme, "push": v.res["theme_raw"].at[v.asof, theme]}], index=[theme])
        blocks += [rows, sub]
    return pd.concat(blocks)[list(SCORECARD_HEADERS)]


def style_scorecard(table: pd.DataFrame):
    def pressure_color(x):
        if pd.isna(x):
            return ""
        alpha = min(abs(x) / 2.0, 1.0) * 0.6
        rgb = "207,34,46" if x > 0 else "26,127,55"  # red = pushing spreads wider, green = tighter
        return f"background-color: rgba({rgb},{alpha:.2f})"

    def subtotal(row):
        bold = "font-weight:700;border-top:1px solid #8c959f;background-color:#f6f8fa"
        return [bold if " theme: " in str(row["factor"]) else "" for _ in row]

    fmt = {"value": "{:.3f}", "z": "{:+.2f}", "z_chg_1m": "{:+.2f}", "pressure": "{:+.2f}", "weight": "{:.0f}", "push": "{:+.2f}",
           "observed": lambda d: "" if pd.isna(d) else f"{d:%Y-%m-%d}"}
    table = table.rename_axis("ID")
    return (table.style.format(fmt, na_rep="")
            .apply(subtotal, axis=1)
            .map(pressure_color, subset=["pressure", "push"])
            .set_properties(subset=["observed"], **{"white-space": "nowrap"})
            .set_properties(subset=["factor", "recipe"], **{"text-align": "left"})
            .relabel_index([SCORECARD_HEADERS[c] for c in table.columns], axis="columns")
            .set_table_styles([{"selector": "th.col_heading", "props": "white-space: normal; max-width: 110px; vertical-align: bottom;"}]))


def theme_numbers(v: View) -> pd.DataFrame:
    """The theme table with readable headings."""
    return explain.theme_table(v.res, v.asof).rename(columns=THEME_HEADERS).round(2)


# ---------- section 6: track record ----------

PNL_LINES = ((MODEL, BLUE, 3.0), (ALWAYS, GREY, 1.6), (TREND, GOLD, 1.6))


def fig_money(v: View) -> go.Figure:
    """Did following the model make money, and more than the simple alternatives? Cumulative money of three rules, with
    the model's drawdown underneath."""
    sc = rules(v)
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.72, 0.28], vertical_spacing=0.08,
                        subplot_titles=("Cumulative money (bp of return, per unit of tilt)", "The model's drawdown: how far below its previous peak (bp)"))
    for label, color, width in PNL_LINES:
        cum = _pnl(v, sc[label]).loc[v.first:].cumsum()
        fig.add_trace(go.Scatter(x=cum.index, y=cum, name=f"{label}: {cum.iloc[-1]:+,.0f} bp total", line=dict(color=color, width=width)), row=1, col=1)
    cum = _pnl(v, sc[MODEL]).loc[v.first:].cumsum()
    dd = cum - cum.cummax().clip(lower=0)
    fig.add_trace(go.Scatter(x=dd.index, y=dd, fill="tozeroy", line=dict(color=BLUE, width=1), showlegend=False), row=2, col=1)
    fig.add_hline(y=0, line_color=GREY, line_width=1, row=1, col=1)
    for label, day in (("second look", pd.Timestamp(v.cfg["second_look_start"])), ("forward record", pd.Timestamp(v.cfg["freeze_date"]))):
        if day > v.first:
            fig.add_vline(x=day, line_dash="dot", line_color=MUTED, line_width=1, row=1, col=1)
            fig.add_annotation(x=day, y=1, xref="x", yref="y domain", text=label, showarrow=False, xanchor="right", xshift=-4, yanchor="top",
                               font=dict(size=11, color=MUTED))
    fig.update_layout(title=f"Money: the model vs two simple alternatives, since {v.first:%Y-%m}, as of {_asof(v)}",
                      height=640, template="plotly_white", margin=dict(r=60, t=90, b=80),
                      legend=dict(orientation="h", x=0, y=-0.08, yanchor="top", font=dict(size=13)))
    return fig


def money_sources_table(v: View) -> pd.DataFrame:
    """Average money a year of each rule since the start, split into the spread move and the carry."""
    sd, delay, bp = v.cfg["spread_duration"], v.cfg["delay"], v.oas * 100.0
    days = pd.Series(bp.index, index=bp.index).diff().dt.days
    years = (v.asof - v.first).days / 365.25
    rows = {}
    for label, sc in rules(v).items():
        pos = money.held(sc, bp.index, delay).shift(1).fillna(0.0)
        move, carry = (-pos * sd * bp.diff()).fillna(0.0).loc[v.first:], (pos * bp.shift(1) * days / 365.0).fillna(0.0).loc[v.first:]
        rows[label] = {"calling the spread move": move.sum() / years, "carry": carry.sum() / years, "total": (move + carry).sum() / years,
                       "return to risk": money.summary(_pnl(v, sc), v.first, v.asof)["ratio"]}
    return pd.DataFrame(rows).T.rename_axis("rule").round({"calling the spread move": 0, "carry": 0, "total": 0, "return to risk": 2})


def performance_table(v: View):
    """The model and the benchmarks over the development sample, the single second look and the forward record."""
    sd, delay, freeze = v.cfg["spread_duration"], v.cfg["delay"], pd.Timestamp(v.cfg["freeze_date"])
    windows = {f"development, {v.start:%Y-%m} to {v.cfg['dev_end'][:7]}": (v.start, pd.Timestamp(v.cfg["dev_end"])),
               f"second look, {v.cfg['second_look_start'][:7]} to {SECOND_LOOK_END:%Y-%m-%d}": (pd.Timestamp(v.cfg["second_look_start"]), SECOND_LOOK_END),
               f"forward record, from {freeze:%Y-%m-%d}": (freeze, v.asof)}
    rows = {}
    for window, (a, b) in windows.items():
        b = min(b, v.asof)
        if a < v.bp.index[0] or a >= b:                       # this machine does not hold the index for this window
            continue
        for label, sc in rules(v).items():
            sc, oas = _evidence_path(v, sc).loc[:b], v.oas.loc[:b]
            daily_money = money.pnl(sc, oas, sd, delay)
            s, c = money.summary(daily_money, a, b), money.calls(sc, oas, sd, delay, a, b)
            full_year = (b - a).days >= 365                   # a rate per year means nothing over a few weeks
            rows[(window, label)] = {"money a year, bp": s["money_py"] if full_year else np.nan, "money in total, bp": daily_money.loc[a:b].sum(),
                                     "return to risk": s["ratio"] if full_year else np.nan, "worst drawdown, bp": s["max_dd"],
                                     "changes a year": money.changes_per_year(sc, a, b) if full_year else np.nan, "calls": len(c),
                                     "calls that made money": (c["money"] > 0).mean(), "direction right": c["right"].mean()}
    table = pd.DataFrame.from_dict(rows, orient="index").rename_axis(["window", "rule"])
    fmt = {"money a year, bp": "{:,.0f}", "money in total, bp": "{:,.0f}", "return to risk": "{:.2f}", "worst drawdown, bp": "{:,.0f}",
           "changes a year": "{:.2f}", "calls": "{:.0f}", "calls that made money": "{:.0%}", "direction right": "{:.0%}"}
    return table.style.format(fmt, na_rep="under a year")


def forward_record(v: View) -> pd.DataFrame:
    """The forward record from the freeze date, with the shadow schedule beside it."""
    r = v.r
    fw, sh = r["forward"], r["shadow"]
    sent = r["submitted_since"].date() if r["submitted_since"] is not None else None
    return pd.DataFrame({"score now": [r["model_score"], r["submitted_score"], sh["score"]], "since": [r["model_since"].date(), sent, sh["since"].date()],
                         "money, bp": [fw["model_only"], fw["as_submitted"], sh["money"]], "counted from": [fw["since"].date(), fw["since"].date(), sh["from"].date()],
                         "the model over the same days, bp": [fw["model_only"], fw["model_only"], sh["model_money"]]},
                        index=["model", "as submitted", "shadow schedule (no vote)"]).round(0)


def fig_money_by_year(v: View) -> go.Figure:
    """When has the model made money? Trailing 3-year money a year, and money by calendar year."""
    sc = rules(v)
    pnl = pd.DataFrame({label: _pnl(v, sc[label]).loc[v.first:] for label in (MODEL, ALWAYS)})
    roll = (pnl.rolling(756).sum() / 3.0).dropna()
    by_year = pnl.groupby(pnl.index.year).sum()
    fig = make_subplots(rows=2, cols=1, vertical_spacing=0.12, subplot_titles=("money a year over the trailing 3 years (bp)", "money by calendar year (bp)"))
    for label, color, width in PNL_LINES[:2]:
        fig.add_trace(go.Scatter(x=roll.index, y=roll[label], line=dict(color=color, width=width), name=label), row=1, col=1)
    fig.add_trace(go.Bar(x=by_year.index, y=by_year[MODEL], name=f"{MODEL}, by year", showlegend=False,
                         marker_color=[SCORE_COLOR[1] if x > 0 else SCORE_COLOR[-1] for x in by_year[MODEL]]), row=2, col=1)
    fig.add_trace(go.Scatter(x=by_year.index, y=by_year[ALWAYS], mode="markers", name=f"{ALWAYS}, by year",
                             marker=dict(symbol="line-ew", size=14, line=dict(width=3, color=INK))), row=2, col=1)
    for row in (1, 2):
        fig.add_hline(y=0, line_color=GREY, line_width=1, row=row, col=1)
    fig.update_layout(title=f"When has the model made money? (bp per unit of tilt), as of {_asof(v)}", height=580, template="plotly_white",
                      legend=dict(orientation="h", x=0, y=-0.1, yanchor="top"))
    return fig


def displaced_money(v: View) -> tuple[float, np.ndarray]:
    """Development-sample money a year of the model, and of its own score path shifted in time by 12 decision dates or
    more: what a rule with the same number and length of calls but no timing would have made."""
    a, b = v.start, pd.Timestamp(v.cfg["dev_end"])
    sc, oas, years = _evidence_path(v, v.model).loc[:b], v.oas.loc[:b], (b - a).days / 365.25
    sd, delay, values = v.cfg["spread_duration"], v.cfg["delay"], sc.to_numpy()
    shifted = np.array([money.pnl(pd.Series(np.roll(values, k), index=sc.index), oas, sd, delay).loc[a:b].sum() / years
                        for k in range(12, len(values) - 12 + 1)])
    return float(money.pnl(sc, oas, sd, delay).loc[a:b].sum() / years), shifted


def phase_money(v: View) -> pd.Series:
    """Development-sample money a year of the same rule decided on each of the 21 possible days of the monthly cycle."""
    a, b, c = v.start, pd.Timestamp(v.cfg["dev_end"]), v.cfg
    oas = v.oas.loc[:b]
    first = crosscheck.trend(oas.dropna(), c["trend_window"]).first_valid_index()
    comp = v.res["composite"]
    return money.across_phases(lambda dates: score.score_on(comp, dates, c["hold"]), oas.index, first, c["phase_step"], oas,
                               c["spread_duration"], c["delay"], a, b)["money_py"]


def fig_credibility(v: View) -> go.Figure:
    """Left: the model's money against its own score path displaced in time. Right: the same rule on every possible
    decision day. Both on the development sample."""
    title = f"How much to believe the money ({v.start:%Y} to {v.cfg['dev_end'][:4]}), as of {_asof(v)}"
    if not v.has_development:
        return _note_figure(title, _needs_history(v))
    actual, shifted = displaced_money(v)
    phases = phase_money(v)
    fig = make_subplots(rows=1, cols=2, subplot_titles=(
        f"displaced: {actual:,.0f}bp a year beats {int((shifted < actual).sum())} of {len(shifted)} shifts",
        f"{len(phases)} decision days: mean {phases.mean():,.0f}bp ({phases.min():,.0f} to {phases.max():,.0f})"))
    fig.update_annotations(font_size=13)
    fig.add_trace(go.Histogram(x=shifted, nbinsx=30, marker_color=GREY, name="displaced score paths"), row=1, col=1)
    fig.add_vline(x=actual, line_color=BLUE, line_width=3, row=1, col=1)
    fig.add_trace(go.Histogram(x=phases, nbinsx=12, marker_color=BLUE, opacity=0.7, name="money a year by decision day"), row=1, col=2)
    fig.add_vline(x=actual, line_color=BLUE, line_width=3, row=1, col=2)
    fig.add_vline(x=0, line_color=INK, line_width=1, row=1, col=2)
    fig.update_xaxes(title_text="money a year, bp")
    fig.update_layout(title=title, height=420, template="plotly_white", showlegend=False)
    return fig


# ---------- section 7: the rule at work ----------

def decision_table(v: View, months: int = 36) -> pd.DataFrame:
    """The last decision dates: the composite, the raw call, the model score, whether it changed that day, and whether
    the hold or a skipped decision kept the old score against the raw call."""
    m = v.model
    c = v.comp.reindex(m.index)
    raw = np.where(c.to_numpy() > 0, -1, 1)
    return pd.DataFrame({"composite": c.round(2), "raw call": raw, "score": m, "changed": m.ne(m.shift()) & m.shift().notna(),
                         "held back": raw != m.to_numpy()}).rename_axis("decision date").tail(months)


def calls_table(v: View, last: int = 12) -> pd.DataFrame:
    """The model's last calls: a call is a run of decision dates with the same score."""
    c = money.calls(v.model, v.oas, v.cfg["spread_duration"], v.cfg["delay"], start=v.first)
    return c.tail(last).round({"months": 1, "money": 0, "oas_change_bp": 0})


def calls_summary(v: View) -> str:
    c = money.calls(v.model, v.oas, v.cfg["spread_duration"], v.cfg["delay"], start=v.first)
    return (f"{len(c)} calls since {v.first:%Y-%m-%d}: {(c['money'] > 0).mean():.0%} made money, {c['right'].mean():.0%} had the direction right; "
            f"mean {c['money'].mean():,.0f}bp, worst {c['money'].min():,.0f}bp, best {c['money'].max():,.0f}bp")


def crosscheck_table(v: View, last: int = 12) -> pd.DataFrame:
    """The index-only cross-check beside the model on the last decision dates. It has no vote."""
    history, tw = v.oas.dropna(), v.cfg["trend_window"]
    gate = crosscheck.live_gate(v.oas, v.model.index, v.cfg["hold"], tw)
    out = pd.DataFrame({"valuation z (above zero: wide)": crosscheck.val_z(history).reindex(gate.index),
                        f"{tw}-day log change (above zero: widening)": crosscheck.trend(history, tw).reindex(gate.index),
                        "cross-check": gate, "model score": v.model.reindex(gate.index)})
    out["reads"] = ["silent" if g == 0 else "agrees" if g == m else "disagrees" for g, m in zip(out["cross-check"], out["model score"])]
    return out.tail(last).round(2).rename_axis("decision date")


# ---------- section 8: reference ----------

def factor_definitions(v: View):
    """The compact definition of every factor: how it is built, from which series, its sign and its weight."""
    f, names = explain.factor_table(v.res, v.asof), _theme_names(v)
    raw = {spec["id"]: raw_inputs(spec, v.settings["derived"]) for spec in _live(v)}
    out = pd.DataFrame({"factor": f["name"], "theme": [f"{t} {names[t]}" for t in f["theme"]], "sign": f["sign"].map({1: "+", -1: "-"}),
                        "weight in theme": f["weight"], "how it is built": f["recipe"], "series behind it": [", ".join(raw[i]) for i in f.index]})
    return (out.style.set_properties(subset=["factor", "theme", "how it is built", "series behind it"], **{"text-align": "left"})
            .set_properties(subset=["sign", "weight in theme"], **{"text-align": "center"}))


def input_table(v: View) -> pd.DataFrame:
    """One row per input: its source, its last observation, its lag rule and the value the model used."""
    return explain.input_table(v.panel, v.status, v.inputs, v.series_map, v.asof)


def derived_table(v: View) -> pd.DataFrame:
    """The panel columns built from the inputs, and their values on the reading date."""
    d = v.settings["derived"]
    return pd.DataFrame({"built as": {name: f"{spec['op']} of {', '.join(spec['inputs'])}" for name, spec in d.items()},
                         "value used": v.panel.loc[v.asof, list(d)]}).rename_axis("derived column")


def rebuild_note(v: View) -> str:
    """The arithmetic of the scorecard against the model's own composite."""
    c = explain.rebuild_check(v.res, v.asof)
    return (f"composite rebuilt from the tables {c['composite rebuilt']:+.6f}; the model's composite {c['composite']:+.6f}\n"
            f"largest gap between a theme's raw reading and the sum of its factors: {c['largest theme gap']:.1e}")


def fig_zscore(v: View, factor: str) -> go.Figure:
    """A factor's raw value with its trailing mean and one standard deviation either side, and the z-score below."""
    f, z = explain.factor_table(v.res, v.asof).loc[factor], v.settings["zscore"]
    d = explain.zscore_detail(v.res["out"]["raw"][factor], z).loc[v.first:v.asof]
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.08, subplot_titles=("raw value against its trailing 10 years", "z-score"))
    fig.add_trace(go.Scatter(x=d.index, y=d["mean"] + d["sd"], mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"), row=1, col=1)
    fig.add_trace(go.Scatter(x=d.index, y=d["mean"] - d["sd"], mode="lines", line=dict(width=0), fill="tonexty", fillcolor="rgba(140,149,159,0.25)",
                             name="trailing mean, one sd either side", hoverinfo="skip"), row=1, col=1)
    fig.add_trace(go.Scatter(x=d.index, y=d["mean"], line=dict(color=MUTED, width=1), name="trailing mean"), row=1, col=1)
    fig.add_trace(go.Scatter(x=d.index, y=d["raw"], line=dict(color=INK, width=1.4), name="raw value"), row=1, col=1)
    fig.add_trace(go.Scatter(x=d.index, y=d["z"], line=dict(color=BLUE), name="z-score"), row=2, col=1)
    fig.add_hline(y=0, line_color=GREY, line_width=1, row=2, col=1)
    fig.update_yaxes(range=[-z["clip"] - 0.2, z["clip"] + 0.2], row=2, col=1)
    fig.update_layout(title=f"How a z-score is made: {factor} {f['name']} ({f['recipe']}), as of {_asof(v)}", height=560, **LAYOUT)
    return fig


def zscore_note(v: View, factor: str) -> str:
    f = explain.factor_table(v.res, v.asof).loc[factor]
    return f"pressure = z times sign = {f['z']:+.2f} times {f['sign']:+d} = {f['pressure']:+.2f}"


# ---------- section 9: candidate factors from Bloomberg and FRED (no vote) ----------

NO_CANDIDATE_DATA = "No data for this on this machine.<br>Bloomberg series arrive with scripts/bbg_pull.py (copilot-implement.md)."
CANDIDATE_HEADERS = {"block": "Block", "factor": "Factor", "value": "Today's value", "z": "Z-score vs 10y history",
                     "z_chg_1m": "Z-score change, last month", "sign": "Sign", "pressure": "Pressure on spreads (red = wider)",
                     "weight": "Weight in theme", "theme": "Theme"}
_CANDIDATES: dict[int, dict] = {}


def _cand(v: View) -> dict:
    """The candidate series and factors for this view's panel, loaded once."""
    key = id(v.panel)
    if key not in _CANDIDATES:
        _CANDIDATES.clear()
        _CANDIDATES[key] = candidates.load(v.panel, v.settings, v.cfg["composite"])
    return _CANDIDATES[key]


def _block_name(c: dict, block: str) -> str:
    return "Shown only" if block == "display" else c["config"]["blocks"][block]["name"]


def candidate_status_table(v: View) -> pd.DataFrame:
    """One row per candidate series: where it comes from, whether its ticker is confirmed, and what this machine holds."""
    c = _cand(v)
    users = {}
    for f in c["defs"].values():
        for s in f["inputs"]:
            users.setdefault(s, []).append(f["id"])
    rows = [{"series": sid, "role": spec["role"], "source": "Bloomberg", "ticker": spec["ticker"] or "to be found", "field": spec["field"] or "to be found",
             "confirmed": "yes" if spec["confirmed"] else "no"} for sid, spec in c["config"]["series"].items() if spec["role"] != "input"]
    rows += [{"series": sid, "role": "candidate", "source": "FRED", "ticker": spec["series"], "field": "", "confirmed": "yes"}
             for sid, spec in c["config"]["fred_series"].items()]
    table = pd.DataFrame(rows).set_index("series")
    held = {s: c["panel"][s].dropna() for s in table.index if s in c["panel"]}
    table["first"] = [f"{held[s].index[0]:%Y-%m-%d}" if s in held and len(held[s]) else "" for s in table.index]
    table["last"] = [f"{held[s].index[-1]:%Y-%m-%d}" if s in held and len(held[s]) else "" for s in table.index]
    table["last value"] = [float(held[s].iloc[-1]) if s in held and len(held[s]) else np.nan for s in table.index]
    table["used by"] = [", ".join(users.get(s, [])) for s in table.index]
    return table


def candidate_blocks_note(v: View) -> str:
    """Which blocks this machine can build, and what the others lack."""
    c = _cand(v)
    lines = [f"- **{b} {_block_name(c, b)}**: complete on this machine." for b in c["blocks"]]
    lines += [f"- **{b} {_block_name(c, b)}**: not complete, lacks {', '.join(lacks)}." for b, lacks in c["skipped"].items()]
    if c["fred_error"]:
        lines.append(f"- FRED candidates were not loaded: {c['fred_error']}.")
    return "\n".join(lines)


def _candidate_pressure(c: dict, block: str, date: pd.Timestamp) -> pd.Series:
    ids = [i for i, f in c["defs"].items() if f["block"] == block and i in c["factors"]["pressure"]]
    return c["factors"]["pressure"].loc[date, ids].dropna()


def fig_candidate_breakdown(v: View, block: str) -> go.Figure:
    """Pressure (z-score times sign) of each factor of one block today, with a diamond at 3 months ago. No vote."""
    c, past_date = _cand(v), _past(v)
    title = f"{block} {_block_name(c, block)} (no vote), as of {_asof(v)}"
    today = _candidate_pressure(c, block, v.asof).sort_values()
    if today.empty:
        return _note_figure(title, NO_CANDIDATE_DATA)
    past = c["factors"]["pressure"].loc[past_date].reindex(today.index)
    labels = [f"{i} {c['defs'][i]['name']}" for i in today.index]
    absent = [i for i, f in c["defs"].items() if f["block"] == block and i not in today.index]
    if block in c["blocks"]:
        comp = c["blocks"][block]["composite"]
        note = (f"Composite with this block: {comp.at[v.asof]:+.2f} (3 months ago {comp.at[past_date]:+.2f}).<br>"
                f"The model's composite: {v.comp.iloc[-1]:+.2f}. No vote.")
    elif block == "display":
        note = "Shown only: never tested and never in a composite." + (f"<br>No data yet for {', '.join(absent)}." if absent else "")
    else:
        note = f"Block composite not built on this machine:<br>no data for {', '.join(absent)}."
    fig = _breakdown_figure(today, past, labels, past_date, title, note)
    fig.update_layout(xaxis_title="pressure on spreads (z-score x sign)")
    return fig


def fig_display_factors(v: View) -> go.Figure:
    """The factors that are shown only: too short a history for a test, or no agreed reading."""
    return fig_candidate_breakdown(v, "display")


def candidate_scorecard(v: View) -> pd.DataFrame:
    """Every candidate and display factor this machine can build, grouped by block, largest pressure first."""
    c = _cand(v)
    f, z = c["factors"], c["factors"]["z"].loc[:v.asof]
    rows = [{"id": i, "block": d["block"], "factor": d["name"], "value": f["raw"].at[v.asof, i], "z": z[i].iloc[-1],
             "z_chg_1m": z[i].iloc[-1] - z[i].iloc[-22], "sign": {1: "+", -1: "-"}[d["sign"]], "pressure": f["pressure"].at[v.asof, i],
             "weight": d.get("weight", np.nan), "theme": d.get("theme", "")} for i, d in c["defs"].items() if i in z]
    if not rows:
        return pd.DataFrame(columns=list(CANDIDATE_HEADERS)).rename_axis("id")
    card = pd.DataFrame(rows).set_index("id")
    order = list(c["config"]["blocks"]) + ["display"]
    parts = [card[card["block"] == b].sort_values("pressure", key=abs, ascending=False) for b in order]
    return pd.concat([p for p in parts if len(p)])[list(CANDIDATE_HEADERS)]


def style_candidates(table: pd.DataFrame):
    def pressure_color(x):
        if pd.isna(x):
            return ""
        rgb = "207,34,46" if x > 0 else "26,127,55"
        return f"background-color: rgba({rgb},{min(abs(x) / 2.0, 1.0) * 0.6:.2f})"

    def first_of_block(col):
        return ["border-top:1px solid #8c959f" if i == 0 or col.iloc[i] != col.iloc[i - 1] else "" for i in range(len(col))]

    fmt = {"value": "{:.3f}", "z": "{:+.2f}", "z_chg_1m": "{:+.2f}", "pressure": "{:+.2f}", "weight": "{:.0f}"}
    return (table.rename_axis("ID").style.format(fmt, na_rep="")
            .apply(first_of_block, subset=["block"])
            .map(pressure_color, subset=["pressure"])
            .set_properties(subset=["factor"], **{"text-align": "left"})
            .relabel_index([CANDIDATE_HEADERS[k] for k in table.columns], axis="columns"))


def fig_candidate_composite(v: View, years: int = 3) -> go.Figure:
    """The model's composite and the composite each complete block would give. A line above zero is a raw call of -1."""
    c = _cand(v)
    title = f"Composite with each candidate block (no vote), as of {_asof(v)}"
    if not c["blocks"]:
        return _note_figure(title, NO_CANDIDATE_DATA)
    start = v.asof - pd.DateOffset(years=years)
    fig = go.Figure(go.Scatter(x=v.comp.loc[start:].index, y=v.comp.loc[start:], name="model (frozen composite)", line=dict(color=INK, width=2.5)))
    for b, res in c["blocks"].items():
        s = res["composite"].loc[start:v.asof]
        fig.add_trace(go.Scatter(x=s.index, y=s, name=f"with {b} {_block_name(c, b)}", line=dict(width=1.5)))
    fig.add_hline(y=0, line=dict(color=GREY, dash="dash"))
    fig.update_layout(title=title, height=440, template="plotly_white", yaxis_title="composite (above zero = wider)",
                      legend=dict(orientation="h", x=0, y=-0.15, yanchor="top"))
    return fig


def candidate_calls_note(v: View) -> str:
    """For each complete block: its raw call today beside the model's, and how often the two have differed."""
    c = _cand(v)
    if not c["blocks"]:
        return "No block is complete on this machine, so there is nothing to compare."
    model_raw, lines = np.sign(-v.comp), []
    for b, res in c["blocks"].items():
        comp = res["composite"].reindex(v.comp.index)
        raw = np.sign(-comp)
        year = (raw != model_raw).loc[v.asof - pd.DateOffset(years=1):].mean()
        lines.append(f"- **{b} {_block_name(c, b)}**: composite {comp.iloc[-1]:+.2f} against the model's {v.comp.iloc[-1]:+.2f}; raw call "
                     f"{int(raw.iloc[-1]):+d} against {int(model_raw.iloc[-1]):+d}; the two raw calls differed on {year:.0%} of days in the last year. No vote.")
    return "\n".join(lines)


def bbg_usage_table() -> pd.DataFrame:
    """What the Bloomberg pull has charged against its budget. Reads the usage log only."""
    cfg = load_bloomberg_config()
    log, now, budget = bbg_store.read_log(ROOT / cfg["usage_log"]), pd.Timestamp.now(), cfg["budget"]
    day = bbg_store.spent(log, now, budget["window_hours"])
    month = bbg_store.spent(log, now, 24 * 30)
    return pd.DataFrame({"values charged": [day["points"], month["points"]], "requests": [day["requests"], month["requests"]],
                         "budget, values": [budget["max_points_per_window"], np.nan], "budget, requests": [budget["max_requests_per_window"], np.nan]},
                        index=[f"last {budget['window_hours']} hours", "last 30 days"])


# ---------- section 10: the neutral zone (tested, not adopted) ----------

CURRENT_RULE = "current rule (no zone)"
BAND_HEADERS = {"enter": "Call when the composite is beyond +/-", "leave": "Back to 0 inside +/-", "sd": "Entry, in standard deviations of the composite",
                "neutral": "Days at 0", "money_py": "Money a year, bp", "ratio": "Return to risk", "max_dd": "Worst drawdown, bp",
                "crisis": "Money a year in 2007-2009, bp", "n_calls": "Calls", "ratio_above": "Decision days (of 21) with better return to risk",
                "today": "Would say today"}
_BAND: dict[int, pd.DataFrame] = {}


def _band_cfg() -> dict:
    return load_challenger_config()["band"]


def band_study(v: View) -> pd.DataFrame:
    """The current rule and each tested neutral zone on the development sample, mean over the 21 decision days, from
    this machine's data. One row per rule. Nothing after the development sample is measured."""
    key = id(v.panel)
    if key not in _BAND:
        band = _band_cfg()
        ph = band_study_mod.phases(v.res["composite"], None, v.oas, v.cfg, band["enter"], band["leave_ratio"], v.start, pd.Timestamp(v.cfg["dev_end"]))
        _BAND.clear()
        _BAND[key] = band_study_mod.summary(ph)
    return _BAND[key]


def band_study_table(v: View):
    """The study as a table: what each threshold costs or gains against the current rule, and what it would say today."""
    if not v.has_development:
        return pd.DataFrame({"note": [_needs_history(v)]})
    band, t = _band_cfg(), band_study(v)
    enters = [np.nan] + band["enter"]
    today = [v.r["model_score"]] + [int(score.band_score_on(v.comp, v.model.index, v.cfg["hold"], e, e * band["leave_ratio"]).iloc[-1]) for e in band["enter"]]
    out = pd.DataFrame({"enter": enters, "leave": [e * band["leave_ratio"] for e in enters], "sd": [e / band["composite_sd"] for e in enters],
                        "neutral": t["neutral"].to_numpy(), "money_py": t["money_py"].to_numpy(), "ratio": t["ratio"].to_numpy(),
                        "max_dd": t["max_dd"].to_numpy(), "crisis": t["crisis"].to_numpy(), "n_calls": t["n_calls"].to_numpy(),
                        "ratio_above": t["ratio_above"].to_numpy(), "today": [SCORE_TEXT[s] for s in today]},
                       index=[CURRENT_RULE] + [f"zone, enter {e:.2f}" for e in band["enter"]])
    fmt = {"enter": "{:.2f}", "leave": "{:.3g}", "sd": "{:.2f}", "neutral": "{:.0%}", "money_py": "{:,.0f}", "ratio": "{:.2f}", "max_dd": "{:,.0f}",
           "crisis": "{:,.0f}", "n_calls": "{:.1f}", "ratio_above": "{:.0f}"}
    return (out.style.format(fmt, na_rep="")
            .apply(lambda row: ["font-weight:700;background-color:#f6f8fa" if row.name == CURRENT_RULE else "" for _ in row], axis=1)
            .relabel_index([BAND_HEADERS[c] for c in out.columns], axis="columns")
            .set_table_styles([{"selector": "th.col_heading", "props": "white-space: normal; max-width: 120px; vertical-align: bottom;"}]))


def fig_band_study(v: View) -> go.Figure:
    """Money a year (bars) and return to risk (line) of the current rule and of each tested neutral zone."""
    title = f"Neutral zone test, {v.start:%Y} to {v.cfg['dev_end'][:4]}, as of {_asof(v)}"
    if not v.has_development:
        return _note_figure(title, _needs_history(v))
    band, t = _band_cfg(), band_study(v)
    labels = ["current rule<br>(no zone)"] + [f"enter {e:.2f}<br>at 0: {n:.0%}" for e, n in zip(band["enter"], t["neutral"].iloc[1:])]
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=labels, y=t["money_py"], name="money a year, bp (lhs)", marker=dict(color=[INK] + [GREY] * len(band["enter"])),
                         text=[f"{x:,.0f}" for x in t["money_py"]], textposition="inside", insidetextanchor="start", textfont=dict(color="white", size=13)), secondary_y=False)
    fig.add_trace(go.Scatter(x=labels, y=t["ratio"], name="return to risk (rhs)", mode="lines+markers+text", text=[f"{x:.2f}" for x in t["ratio"]],
                             textposition="top center", line=dict(color=GOLD, width=2), marker=dict(size=9)), secondary_y=True)
    fig.update_yaxes(title_text="money a year, bp", secondary_y=False, range=[0, float(t["money_py"].max()) * 1.6])   # bars end below the line
    fig.update_yaxes(title_text="return to risk", secondary_y=True, showgrid=False, range=[0, float(t["ratio"].max()) * 1.35], dtick=0.2, tickformat=".1f")
    fig.update_xaxes(tickangle=0)
    fig.update_layout(title=title, height=460, template="plotly_white", legend=dict(orientation="h", x=0, y=-0.22, yanchor="top"))
    return fig


def band_verdict_note(v: View) -> str:
    """The result of the study in words, with this machine's figures, and what was decided by the rule fixed before the run."""
    band = _band_cfg()
    decided = ("**Decided by the rule fixed before the run: no neutral zone is adopted.** No threshold had a better return to risk than the current "
               "rule on at least 16 of the 21 decision days." if band["chosen"] is None else
               f"**Chosen by the rule fixed before the run: enter {band['chosen']['enter']:.2f}, back to 0 inside {band['chosen']['leave']:.3g}. No vote.**")
    if not v.has_development:
        return f"{decided} The committed result is `{band['report']}`. {_needs_history(v)}"
    t = band_study(v)
    cur, narrow, best = t.iloc[0], t.iloc[1], t.iloc[1:].sort_values("ratio").iloc[-1]
    return (f"- The current rule made **{cur['money_py']:,.0f}bp a year** at a return to risk of **{cur['ratio']:.2f}**.\n"
            f"- The narrowest zone (enter {band['enter'][0]:.2f}) sat at 0 on {narrow['neutral']:.0%} of days and made {narrow['money_py']:,.0f}bp a year "
            f"at {narrow['ratio']:.2f}: sitting out gave up {cur['money_py'] - narrow['money_py']:,.0f}bp a year.\n"
            f"- The best zone on return to risk reached {best['ratio']:.2f}, still below the current rule's {cur['ratio']:.2f}. Every zone made less money, "
            "and every zone made less money per unit of risk.\n"
            f"- {decided} The committed result, on the frozen data, is `{band['report']}`; the design is `docs/model/neutral_zone_design.md`.\n"
            "- A 0 remains Jeff's override, logged with a reason.")
