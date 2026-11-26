"""The charts of README.md: the model's call against the index OAS, and the composite by theme and by factor.
The two bar charts hold the model's own output only. The top chart also draws the index the score is judged on:
the ICE index at home, and the Bloomberg US Agg Corporate Index once the target is switched on the work machine,
where all three images are redrawn and replaced (copilot-implement.md, Phase 4).

Usage: python scripts/readme_charts.py

Writes one page per chart under runs/readme/ (not in git). To refresh the images of the README:
  1. run this script;
  2. open each page in a browser and click the camera button at the top right of the chart ("Download plot as a
     png"): the file comes out with the right name, size and resolution;
  3. move the files into assets/readme/, replacing the old ones, and commit them.

The two bar charts are the notebook's own figures, restyled by `figure_style` as compact figures for a document: the
README shows them 840 pixels wide. To add a chart, add one line to CHARTS. A block of candidate factors, once it has
data, is `lambda v: figure_style(report.fig_candidate_breakdown(v, "b1"), v, "Candidate factors: index valuation")`;
factors that join the model appear in the factor chart on their own.
"""
import re

import plotly.graph_objects as go

from ig_oas import report
from ig_oas.config import ROOT

FONT = "Inter, 'Segoe UI', Helvetica, Arial, sans-serif"
GRID = "#e6e9ed"
SQUARE, DIAMOND = chr(0x25A0), chr(0x25C6)          # a filled square and a filled diamond, for the legend line
WIDTH, EDGE, RIGHT, TOP, BOTTOM = 760, 14, 24, 98, 62
LABEL_PX = 5.9                                      # width of an average character of a row label at this font size


def figure_style(fig: go.Figure, v: report.View, title: str, row_height: int = 23, note: str | None = None) -> go.Figure:
    """A breakdown chart as a compact figure: a short title and the legend written out under it, both flush with the
    left edge; thin bars on a light grid; and the chart's own note (or `note`) in small type under the axis."""
    past = v.comp.index[-1 - report.LOOKBACK]
    labels = [re.sub(r"\s*\(share \d+%\)$", "", str(y)) for y in fig.data[0].y]          # a theme's share is one sixth for all of them
    labels = [re.sub(r"^(\w+) +", r"\1  ", y) for y in labels]                             # the code, two spaces, the name
    for trace in fig.data[:2]:                                                             # the bars and the diamonds share the rows
        trace.y = labels
    left = int(max(len(y) for y in labels) * LABEL_PX) + EDGE + 12
    plot = WIDTH - left - RIGHT
    wider, tighter = report.SCORE_COLOR[-1], report.SCORE_COLOR[1]
    key = (f"<span style='color:{wider}'>{SQUARE}</span> toward wider spreads   <span style='color:{tighter}'>{SQUARE}</span> toward tighter   "
           f"{DIAMOND} three months earlier ({past:%Y-%m-%d})")
    head = (f"<b>{title}</b><br><span style='font-size:12px;color:{report.MUTED}'>Contribution to the composite, as of {v.asof:%Y-%m-%d}</span>"
            f"<br><span style='font-size:12px'>{key}</span>")
    fig.update_traces(selector=dict(type="bar"), width=0.66, marker_line_width=0)
    fig.update_traces(selector=dict(type="scatter"), marker=dict(size=8))
    fig.update_layout(template="plotly_white", font=dict(family=FONT, size=12.5, color=report.INK), showlegend=False,
                      width=WIDTH, height=len(labels) * row_height + TOP + BOTTOM, margin=dict(l=left, r=RIGHT, t=TOP, b=BOTTOM),
                      title=dict(text=head, x=0, xref="container", xanchor="left", y=1, yref="container", yanchor="top", pad=dict(t=26, l=EDGE), font=dict(size=16)),
                      plot_bgcolor="white", paper_bgcolor="white")
    fig.update_xaxes(title_text=None, gridcolor=GRID, zeroline=True, zerolinecolor=report.INK, zerolinewidth=1, tickfont=dict(size=11, color=report.MUTED),
                     tickformat="+.2f", ticks="outside", ticklen=3, tickcolor=GRID)
    fig.update_yaxes(showgrid=False, tickfont=dict(size=12.5), automargin=False, ticksuffix="  ", range=[-0.62, len(labels) - 0.38])
    fig.update_annotations(font=dict(size=11, color=report.MUTED), yshift=-26, x=-(left - EDGE) / plot, xref="paper", xanchor="left")
    if note is not None:
        fig.update_annotations(text=note)
    return fig


def themes(v: report.View) -> go.Figure:
    past = v.comp.index[-1 - report.LOOKBACK]
    note = f"The six bars add up to the composite: {v.comp.iloc[-1]:+.2f} (three months earlier: {v.comp.at[past]:+.2f}). Each theme counts for one sixth."
    return figure_style(report.fig_theme_breakdown(v), v, "The composite by theme", 34, note)


def call_vs_index(v: report.View) -> go.Figure:
    fig = report.fig_call_vs_index(v)
    fig.update_layout(font=dict(family=FONT, size=14, color=report.INK), title=dict(font=dict(size=19)), width=1100, height=600,
                      margin=dict(l=72, r=22, t=104, b=36), plot_bgcolor="white", paper_bgcolor="white")
    fig.update_xaxes(gridcolor=GRID, tickfont=dict(size=12, color=report.MUTED))
    fig.update_yaxes(gridcolor=GRID, tickfont=dict(size=12, color=report.MUTED), title_font=dict(size=12.5, color=report.MUTED))
    return fig


# file name (in assets/readme/): (figure, pixel scale of the saved image)
CHARTS = {
    "call-vs-index": (call_vs_index, 2.5),
    "theme-drivers": (themes, 3),
    "factor-drivers": (lambda v: figure_style(report.fig_factor_breakdown(v), v, "The composite by factor"), 3),
}


def main() -> None:
    v = report.load()
    out = ROOT / "runs" / "readme"
    out.mkdir(parents=True, exist_ok=True)
    for name, (build, scale) in CHARTS.items():
        fig = build(v)
        fig.write_html(out / f"{name}.html", include_plotlyjs=True, full_html=True,
                       config={"toImageButtonOptions": {"format": "png", "filename": name, "width": fig.layout.width, "height": fig.layout.height, "scale": scale}})
        print(f"runs/readme/{name}.html  ({fig.layout.width} x {fig.layout.height}, saved at {scale}x)")
    print(f"charts as of {v.asof.date()}: open each page, click the camera button, move the png files into assets/readme/")


if __name__ == "__main__":
    main()
