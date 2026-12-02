"""APP ONLY: the look of the professional version (colours, page styles, tables, charts).

Nothing in this file calculates a result. It only formats numbers that app.py gets from core.py
and draws them, so it cannot change any number of the notebook.
"""

from html import escape

import altair as alt
import pandas as pd

# ---------------------------------------------------------------------------
# Colours: one dark-blue theme. One colour per portfolio, the same in every chart
# (checked for colour-blind readers on the card background).
# ---------------------------------------------------------------------------
NAVY = {
    "ink": "#e8eef8", "muted": "#93a7c4", "faint": "#6b80a3",
    "bg": "#0a1730", "card": "#0f2142", "card2": "#14294f", "line": "#1d3560", "line_strong": "#2c4a7d",
    "accent": "#4c8dff", "accent_soft": "rgba(76, 141, 255, 0.14)",
    "tint": "rgba(76, 141, 255, 0.09)", "pos": "#3ccf91", "neg": "#ff7a85",
    "pos_soft": "rgba(60, 207, 145, 0.13)", "neg_soft": "rgba(255, 122, 133, 0.13)",
    "warn_bg": "rgba(227, 165, 59, 0.10)", "warn_rule": "#e3a53b",
    "surface": "#0f2142",
    "series": {"Trend strategy": "#4f8fdc", "Static 80/20": "#c48a26", "SPY": "#1ea58c",
               # Strategy lab: the user's variant (magenta) is only drawn with the blue and amber lines
               "Your variant": "#e24d8b", "Notebook strategy": "#4f8fdc"},
    # monthly-returns heatmap: red (loss) -> neutral (about 0) -> blue (gain)
    "div_neg": "#d94a55", "div_mid": "#283246", "div_pos": "#3d7fe0",
    # notebook section 4.1 order: SPY, EFA, EEM, IEF, GLD, T-bills
    "holdings": ["#2a62c9", "#6aa0f0", "#b8d2f8", "#22a68d", "#d6a73a", "#4b5f86"],
}
FONT = "Inter"


def palette(dark=True):
    """The app has one dark-blue look (the light/dark setting of the viewer does not change it)."""
    return NAVY


# ---------------------------------------------------------------------------
# Page styles
# ---------------------------------------------------------------------------
def css(p):
    return f"""<style>
:root {{
  --ink:{p['ink']}; --muted:{p['muted']}; --faint:{p['faint']}; --bg:{p['bg']}; --card:{p['card']}; --card2:{p['card2']};
  --line:{p['line']}; --line-strong:{p['line_strong']}; --accent:{p['accent']}; --accent-soft:{p['accent_soft']};
  --tint:{p['tint']}; --pos:{p['pos']}; --neg:{p['neg']}; --pos-soft:{p['pos_soft']}; --neg-soft:{p['neg_soft']};
  --warn-bg:{p['warn_bg']}; --warn-rule:{p['warn_rule']};
}}
.stApp {{ background: radial-gradient(1200px 600px at 85% -10%, rgba(76,141,255,0.10), transparent 60%), var(--bg); }}
.block-container {{ padding-top: 2rem; padding-bottom: 2rem; max-width: 1340px; }}
header[data-testid="stHeader"] {{ background: transparent; }}
div[data-testid="stElementContainer"]:has(> div > div > div > style) {{ display: none; }}
.num, .fs-kpi-v, .fs-table {{ font-variant-numeric: tabular-nums; }}

/* hero */
.fs-head {{ position: relative; overflow: hidden; border-radius: 16px; padding: 22px 26px 18px;
  background: linear-gradient(125deg, #0d2350 0%, #123570 48%, #1a4d9e 100%);
  border: 1px solid rgba(124, 170, 255, 0.22); box-shadow: 0 10px 30px rgba(3, 10, 25, 0.35); }}
.fs-head::after {{ content: ""; position: absolute; right: -80px; top: -120px; width: 380px; height: 380px; border-radius: 50%;
  background: radial-gradient(circle, rgba(120, 170, 255, 0.28), transparent 65%); pointer-events: none; }}
.fs-over {{ display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; font-size: 11px; letter-spacing: .1em;
  text-transform: uppercase; color: #a9c1e8; font-weight: 600; position: relative; z-index: 1; }}
.fs-title-row {{ display: flex; justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap;
  position: relative; z-index: 1; }}
.fs-title {{ font-size: 30px; font-weight: 700; letter-spacing: -.02em; margin: 8px 0 4px; color: #ffffff; line-height: 1.15; }}
.fs-sub {{ font-size: 14px; color: #c3d4ef; max-width: 880px; line-height: 1.55; position: relative; z-index: 1; }}
.fs-badge {{ font-size: 11px; letter-spacing: .04em; font-weight: 600; color: #ffffff; padding: 6px 12px; border-radius: 999px;
  background: rgba(255, 255, 255, 0.10); border: 1px solid rgba(255, 255, 255, 0.22); white-space: nowrap; }}
.fs-badge::before {{ content: ""; display: inline-block; width: 7px; height: 7px; border-radius: 50%; background: #3ccf91;
  box-shadow: 0 0 0 3px rgba(60, 207, 145, 0.25); margin-right: 8px; vertical-align: 1px; }}
.fs-badge.custom::before {{ background: #e3a53b; box-shadow: 0 0 0 3px rgba(227, 165, 59, 0.25); }}
.fs-facts {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; position: relative; z-index: 1; }}
.fs-facts > div {{ background: rgba(6, 18, 42, 0.38); border: 1px solid rgba(124, 170, 255, 0.18); border-radius: 10px;
  padding: 7px 12px; }}
.fs-k {{ display: block; font-size: 10px; letter-spacing: .08em; text-transform: uppercase; color: #8fabd6; font-weight: 600; }}
.fs-v {{ display: block; font-size: 13px; color: #ffffff; font-weight: 500; white-space: nowrap; }}
.fs-notice {{ background: var(--warn-bg); border: 1px solid rgba(227, 165, 59, 0.35); border-radius: 10px; padding: 9px 14px;
  font-size: 12.5px; color: var(--ink); margin: 12px 0 0; }}

/* key figures */
.fs-kpis {{ display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; margin: 16px 0 6px; }}
.fs-kpis.n3 {{ grid-template-columns: repeat(3, minmax(0, 1fr)); margin-top: 4px; }}
.fs-kpis.n2 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
.fs-kpi {{ background: linear-gradient(180deg, var(--card2), var(--card)); border: 1px solid var(--line); border-radius: 14px;
  padding: 14px 16px 13px; }}
.fs-kpis.flat .fs-kpi {{ background: var(--card2); }}
.fs-kpi-l {{ font-size: 11px; letter-spacing: .05em; text-transform: uppercase; color: var(--muted); font-weight: 600; }}
.fs-kpi-v {{ font-size: 27px; font-weight: 700; color: var(--ink); line-height: 1.2; margin-top: 6px; letter-spacing: -.02em; }}
.fs-kpi-v.small {{ font-size: 15px; font-weight: 600; padding: 6px 0 4px; letter-spacing: 0; }}
.fs-kpi-s {{ font-size: 12px; color: var(--muted); margin-top: 6px; line-height: 1.6; min-height: 3.2em; }}
.fs-kpi-s b {{ font-weight: 600; padding: 1px 7px; border-radius: 999px; background: var(--accent-soft); color: var(--ink); }}
.fs-kpi-s b.up {{ color: var(--pos); background: var(--pos-soft); }}
.fs-kpi-s b.down {{ color: var(--neg); background: var(--neg-soft); }}
@media (max-width: 1100px) {{ .fs-kpis {{ grid-template-columns: repeat(3, minmax(0, 1fr)); }} }}
@media (max-width: 640px) {{ .fs-kpis, .fs-kpis.n3 {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }}
  .fs-title {{ font-size: 24px; }} }}

/* cards: the containers app.py opens with card() */
div[class*="st-key-card"] {{ background: linear-gradient(180deg, var(--card2) 0%, var(--card) 160px);
  border: 1px solid var(--line) !important; border-radius: 16px !important; padding: 18px 20px 16px !important;
  box-shadow: 0 10px 28px rgba(3, 10, 25, 0.28); }}

/* section headings inside cards */
.fs-sec {{ display: flex; justify-content: space-between; align-items: baseline; gap: 16px; flex-wrap: wrap; margin: 2px 0 10px; }}
.fs-sec-t {{ font-size: 16px; font-weight: 650; color: var(--ink); letter-spacing: -.01em; }}
.fs-sec-n {{ font-size: 12px; color: var(--muted); }}
.fs-note {{ font-size: 11.5px; color: var(--muted); line-height: 1.6; margin: 8px 0 0; }}
.fs-note b {{ color: var(--ink); font-weight: 600; }}

/* tables */
.fs-wrap {{ overflow-x: auto; }}
div[data-testid="stElementContainer"]:has(.fs-wrap) + div[data-testid="stElementContainer"]:has(.fs-wrap) {{ margin-top: 12px; }}
.stMarkdown table.fs-table {{ width: 100%; border-collapse: separate; border-spacing: 0; border: none; margin: 0;
  font-size: 12.5px; color: var(--ink); }}
.stMarkdown table.fs-table th, .stMarkdown table.fs-table td {{ border: none; border-bottom: 1px solid var(--line);
  padding: 7px 12px; text-align: right; white-space: nowrap; background: transparent; }}
.stMarkdown table.fs-table thead th {{ font-size: 10.5px; letter-spacing: .06em; text-transform: uppercase; color: var(--muted);
  font-weight: 600; background: var(--card2); border-bottom: none; padding-top: 7px; padding-bottom: 7px; vertical-align: bottom;
  white-space: normal; }}
.stMarkdown table.fs-table thead tr:first-child th:first-child {{ border-top-left-radius: 8px; }}
.stMarkdown table.fs-table thead tr:first-child th:last-child {{ border-top-right-radius: 8px; }}
.stMarkdown table.fs-table thead tr:last-child th:first-child {{ border-bottom-left-radius: 8px; }}
.stMarkdown table.fs-table thead tr:last-child th:last-child {{ border-bottom-right-radius: 8px; }}
.stMarkdown table.fs-table thead tr.grp th:first-child {{ border-bottom-left-radius: 0; }}
.stMarkdown table.fs-table thead tr.grp th:last-child {{ border-bottom-right-radius: 0; }}
.stMarkdown table.fs-table thead tr.grp th {{ color: var(--ink); font-size: 11px; text-align: center; padding-bottom: 2px; }}
.stMarkdown table.fs-table thead tr.grp + tr th:first-child {{ border-top-left-radius: 0; }}
.stMarkdown table.fs-table thead tr.grp + tr th:last-child {{ border-top-right-radius: 0; }}
.stMarkdown table.fs-table th.rh {{ text-align: left; font-weight: 500; color: var(--ink); }}
.stMarkdown table.fs-table thead th.rh {{ color: var(--muted); font-weight: 600; }}
.stMarkdown table.fs-table .gs {{ border-left: 1px solid var(--line); }}
.stMarkdown table.fs-table thead .gs {{ border-left: 1px solid var(--line-strong); }}
.stMarkdown table.fs-table td.hl {{ background: var(--tint); }}
.stMarkdown table.fs-table thead th.hl {{ color: #9cc0ff; }}
.stMarkdown table.fs-table tr.rowhl td, .stMarkdown table.fs-table tr.rowhl th {{ font-weight: 650; background: var(--accent-soft); }}
.stMarkdown table.fs-table tr.sum td, .stMarkdown table.fs-table tr.sum th {{ border-top: 1px solid var(--line-strong); }}
.stMarkdown table.fs-table tbody tr:last-child td, .stMarkdown table.fs-table tbody tr:last-child th {{ border-bottom: none; }}
.stMarkdown table.fs-table tbody tr:hover td, .stMarkdown table.fs-table tbody tr:hover th {{ background: rgba(76, 141, 255, 0.07); }}
.stMarkdown table.fs-table td.neg {{ color: var(--neg); }}
.stMarkdown table.fs-table td.pos {{ color: var(--pos); }}

/* methodology */
.fs-check {{ display: flex; gap: 10px; align-items: flex-start; padding: 9px 0; border-bottom: 1px solid var(--line);
  font-size: 12.5px; color: var(--ink); line-height: 1.45; }}
.fs-check:last-child {{ border-bottom: none; }}
.fs-pill {{ flex: 0 0 auto; font-size: 10px; font-weight: 700; letter-spacing: .06em; padding: 3px 8px; border-radius: 999px;
  margin-top: 1px; min-width: 44px; text-align: center; }}
.fs-pill.ok {{ color: var(--pos); background: var(--pos-soft); }} .fs-pill.bad {{ color: var(--neg); background: var(--neg-soft); }}
.fs-pill.na {{ color: var(--muted); background: var(--card2); }}
.fs-text {{ font-size: 13.5px; line-height: 1.65; color: var(--ink); max-width: 780px; }}
.fs-text h4 {{ font-size: 15px; font-weight: 650; margin: 18px 0 4px; color: var(--ink); padding: 0; }}
.fs-text h4:first-child {{ margin-top: 4px; }}
.fs-text p {{ margin: 0 0 8px; color: #c9d6ea; }}
.fs-text code {{ font-size: 12px; }}
.fs-foot {{ margin-top: 26px; padding-top: 12px; border-top: 1px solid var(--line); font-size: 11px; color: var(--faint);
  line-height: 1.55; }}

/* Streamlit widgets */
[role="tablist"] {{ gap: 4px; background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 4px;
  width: fit-content; max-width: 100%; margin: 14px 0 4px; }}
[data-testid="stTab"] {{ padding: 7px 16px !important; border-radius: 9px; }}
[data-testid="stTab"] p {{ font-size: 13px; font-weight: 600; color: var(--muted); }}
[data-testid="stTab"][aria-selected="true"] {{ background: linear-gradient(180deg, #1f4a92, #1a3f7d); box-shadow: 0 2px 10px rgba(5, 15, 40, .4); }}
[data-testid="stTab"][aria-selected="true"] p {{ color: #ffffff; }}
.react-aria-SelectionIndicator {{ display: none !important; }}
section[data-testid="stSidebar"] .sb-title {{ font-size: 15px; font-weight: 700; color: var(--ink); margin: 0 0 2px; }}
section[data-testid="stSidebar"] .sb-sub {{ font-size: 12px; color: var(--muted); margin: 0 0 6px; }}
section[data-testid="stSidebar"] .sb-group {{ font-size: 10.5px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase;
  color: #7fa6e8; margin: 16px 0 -4px; padding-top: 12px; border-top: 1px solid var(--line); }}
section[data-testid="stSidebar"] label p {{ font-size: 13px; }}
.stDownloadButton button, .stButton button {{ font-size: 12.5px; border-radius: 10px; }}

/* controls inside cards (Strategy lab, Monte Carlo) */
div[class*="st-key-card"] label p {{ font-size: 12.5px; color: var(--muted); font-weight: 600; }}
.fs-sub-h {{ font-size: 10.5px; font-weight: 700; letter-spacing: .1em; text-transform: uppercase; color: #7fa6e8;
  margin: 10px 0 -2px; padding-top: 12px; border-top: 1px solid var(--line); }}
.fs-inline {{ display: flex; flex-wrap: wrap; gap: 8px; align-items: center; font-size: 12.5px; color: var(--muted); }}
.fs-chip {{ display: inline-block; padding: 3px 10px; border-radius: 999px; background: var(--card2); border: 1px solid var(--line);
  color: var(--ink); font-weight: 600; font-size: 12px; }}
.fs-chip.warn {{ border-color: rgba(227, 165, 59, 0.55); background: var(--warn-bg); }}
.fs-tag {{ display: inline-block; font-size: 10px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; padding: 2px 8px;
  border-radius: 999px; color: #9cc0ff; background: var(--accent-soft); margin-left: 8px; vertical-align: 2px; }}
</style>"""


# ---------------------------------------------------------------------------
# Number formats
# ---------------------------------------------------------------------------
def fmt(x, pattern):
    """Format a number, showing missing values as – and never -0.00% (same rule as the original app)."""
    if isinstance(x, str):
        return x
    if pd.isna(x):
        return "–"
    text = pattern.format(x)
    text = text[1:] if text.startswith("-") and not any(c in "123456789" for c in text) else text
    return text.replace("-", "\u2212")      # typographic minus sign


def sign_class(x, better="higher", eps=5e-7):
    """'up' if x is good news, 'down' if bad news, '' if about zero."""
    if isinstance(x, str) or pd.isna(x) or abs(x) < eps:
        return ""
    good = x > 0 if better == "higher" else x < 0
    return "up" if good else "down"


# ---------------------------------------------------------------------------
# HTML blocks
# ---------------------------------------------------------------------------
def section(title, note=""):
    n = f"<span class='fs-sec-n'>{escape(note)}</span>" if note else ""
    return f"<div class='fs-sec'><span class='fs-sec-t'>{escape(title)}</span>{n}</div>"


def note(text):
    """Small print under a table or chart. `text` may hold <b> tags."""
    return f"<div class='fs-note'>{text}</div>"


def kpis(items, cls=""):
    """items: list of (label, value text, sub-line html)."""
    cells = "".join(
        f"<div class='fs-kpi'><div class='fs-kpi-l'>{escape(l)}</div>"
        f"<div class='fs-kpi-v{' small' if len(v) > 16 else ''}'>{escape(v)}</div>"
        f"<div class='fs-kpi-s'>{s}</div></div>"
        for l, v, s in items
    )
    return f"<div class='fs-kpis {cls}'>{cells}</div>"


def table(df, cell, *, key, first_header="", highlight=(), row_class=None, auto_width=False):
    """A dense report table.

    df     : DataFrame; columns may have two levels (group, sub-column).
    cell   : function(value, row label, column label) -> (text, css class).
    key    : name written on the table (data-key), used by the verification script.
    highlight : top-level column labels to shade (the strategy).
    row_class : function(row label) -> css class for the row, or None.
    """
    cols = list(df.columns)
    two = isinstance(df.columns, pd.MultiIndex)
    tops = [c[0] if two else c for c in cols]
    starts = {i for i, t in enumerate(tops) if i == 0 or t != tops[i - 1]}

    def cls(i):
        out = []
        if two and i in starts and i > 0:
            out.append("gs")
        if tops[i] in highlight:
            out.append("hl")
        return " ".join(out)

    head = ""
    if two:
        groups = []
        for i, t in enumerate(tops):
            if i in starts:
                groups.append([t, 1, i])
            else:
                groups[-1][1] += 1
        head += "<tr class='grp'><th class='rh blank'></th>" + "".join(
            f"<th colspan='{n}' class='{cls(i)}'>{escape(str(t))}</th>" for t, n, i in groups) + "</tr>"
        subs = [c[1] for c in cols]
    else:
        subs = tops
    head += f"<tr><th class='rh'>{escape(first_header)}</th>" + "".join(
        f"<th class='{cls(i)}'>{escape(str(s))}</th>" for i, s in enumerate(subs)) + "</tr>"

    body = ""
    for r, row in enumerate(df.index):
        rc = row_class(row) if row_class else ""
        tds = ""
        for i, col in enumerate(cols):
            v = df.iat[r, i]          # keeps each column's type (iterrows would turn integers into floats)
            text, extra = cell(v, row, col)
            klass = " ".join(k for k in [cls(i), extra] if k)
            tds += f"<td class='{klass}'>{escape(text)}</td>"
        body += f"<tr class='{rc}'><th class='rh'>{escape(str(row))}</th>{tds}</tr>"
    width = " auto" if auto_width else ""
    return (f"<div class='fs-wrap'><table class='fs-table{width}' data-key='{key}'>"
            f"<thead>{head}</thead><tbody>{body}</tbody></table></div>")


def checks(items):
    rows = ""
    for name, ok in items.items():
        pill = ("ok", "PASS") if ok else (("na", "N/A") if ok is None else ("bad", "FAIL"))
        rows += f"<div class='fs-check'><span class='fs-pill {pill[0]}'>{pill[1]}</span><span>{escape(name)}</span></div>"
    return f"<div class='fs-panel'>{rows}</div>"


# ---------------------------------------------------------------------------
# Charts (Altair): thin lines, light grid, no chart junk
# ---------------------------------------------------------------------------
def style(chart, p, height):
    return (
        chart.properties(height=height)
        .configure(font=FONT, background="transparent", padding={"left": 2, "right": 6, "top": 6, "bottom": 2})
        .configure_view(stroke=None)
        .configure_axis(labelColor=p["muted"], titleColor=p["muted"], labelFontSize=11, titleFontSize=11,
                        titleFontWeight=500, gridColor=p["line"], domainColor=p["line_strong"], tickColor=p["line_strong"],
                        labelPadding=6)
        .configure_axisY(domain=False, ticks=False, titlePadding=10)
        .configure_axisX(grid=False, tickSize=4)
        .configure_legend(labelColor=p["ink"], labelFontSize=12, symbolStrokeWidth=3, symbolSize=180,
                          orient="top", title=None, padding=0, offset=10, columnPadding=18)
    )


def line_chart(df, p, y_title, y_format, log=False, height=360, zero_rule=False, fill=None):
    """Lines with a hover crosshair that lists every portfolio for the month under the pointer.
    fill: name of one series to shade below its line (a soft gradient)."""
    order = list(df.columns)
    long = df.rename_axis("Date").reset_index().melt("Date", var_name="Portfolio", value_name="Value")
    color = alt.Color("Portfolio:N", scale=alt.Scale(domain=order, range=[p["series"][c] for c in order]),
                      legend=alt.Legend(symbolType="stroke"))
    y_scale = alt.Scale(type="log") if log else alt.Scale(zero=False)
    x = alt.X("Date:T", title=None, axis=alt.Axis(format="%Y", tickCount="year"))
    y = alt.Y("Value:Q", title=y_title, scale=y_scale, axis=alt.Axis(format=y_format, tickCount=6))
    base = alt.Chart(long).encode(x=x, y=y, color=color)
    lines = base.mark_line(strokeWidth=2, strokeCap="round", strokeJoin="round")
    hover = alt.selection_point(nearest=True, on="pointerover", fields=["Date"], empty=False, clear="pointerout")
    tooltip = [alt.Tooltip("Date:T", title="Month", format="%b %Y")] + [
        alt.Tooltip(field=c, type="quantitative", title=c, format=y_format) for c in order
    ]
    rule = (
        alt.Chart(long)
        .transform_pivot("Portfolio", value="Value", groupby=["Date"])
        .mark_rule(color=p["faint"], strokeWidth=1)
        .encode(x="Date:T", opacity=alt.condition(hover, alt.value(0.8), alt.value(0)), tooltip=tooltip)
        .add_params(hover)
    )
    points = base.mark_point(filled=True, size=60, stroke=p["surface"], strokeWidth=1.5).encode(
        opacity=alt.condition(hover, alt.value(1), alt.value(0))
    ).transform_filter(hover)
    layers = [lines, rule, points]
    if fill in order and not log:
        c = p["series"][fill]
        area = alt.Chart(long[long["Portfolio"] == fill]).mark_area(
            line=False,
            color=alt.Gradient(gradient="linear", x1=1, x2=1, y1=1, y2=0,
                               stops=[alt.GradientStop(color=c + "00", offset=0),
                                      alt.GradientStop(color=c + "55", offset=1)]),
        ).encode(x=x, y=y)
        layers.insert(0, area)
    if zero_rule:
        layers.insert(0, alt.Chart(pd.DataFrame({"y": [0]})).mark_rule(color=p["line_strong"], strokeWidth=1).encode(y="y:Q"))
    return style(alt.layer(*layers), p, height)


def exposure_chart(exposure, p, height=320):
    """Stacked shares per holding (notebook section 4.1): SPY at the bottom, T-bills on top."""
    exposure = exposure.copy()
    exposure.loc[exposure.index[-1] + pd.DateOffset(months=1)] = exposure.iloc[-1]   # so the last month is drawn
    order = list(exposure.columns)
    top = exposure.cumsum(axis=1)
    long = pd.concat(
        [pd.DataFrame({"Date": exposure.index, "Holding": h, "Weight": exposure[h],
                       "Bottom": top[h] - exposure[h], "Top": top[h]}) for h in order],
        ignore_index=True,
    )
    area = alt.Chart(long).mark_area(interpolate="step-after").encode(
        x=alt.X("Date:T", title=None, axis=alt.Axis(format="%Y", tickCount="year")),
        y=alt.Y("Top:Q", title="Share of the portfolio", axis=alt.Axis(format=".0%", tickCount=5),
                scale=alt.Scale(domain=[0, 1])),
        y2="Bottom:Q",
        color=alt.Color("Holding:N", sort=order, scale=alt.Scale(domain=order, range=p["holdings"]),
                        legend=alt.Legend(symbolType="square")),
        tooltip=[alt.Tooltip("Date:T", title="Month", format="%b %Y"), "Holding:N",
                 alt.Tooltip("Weight:Q", format=".1%")],
    )
    return style(area, p, height)


# ---------------------------------------------------------------------------
# Charts for the extra analyses (Strategy lab, tail risk, monthly returns, Monte Carlo)
# ---------------------------------------------------------------------------
def heatmap(grid, p, diff=False):
    """Monthly returns: one row per year, one column per month, plus the year's compounded return.
    Red = loss, blue = gain, neutral = about zero; every cell also shows its value, so colour is never
    the only cue. The Year column has its own, wider colour scale."""
    long = grid.rename_axis("Row").reset_index().melt("Row", var_name="Month", value_name="Return").dropna()
    long["Row"] = long["Row"].astype(str)
    long["Label"] = long["Return"].map(lambda v: fmt(v, "{:+.1%}" if diff else "{:.1%}"))
    order = list(grid.columns)
    x = alt.X("Month:N", sort=order, title=None,
              axis=alt.Axis(orient="top", labelAngle=0, labelFontWeight=600, ticks=False, domain=False),
              scale=alt.Scale(paddingInner=0.08))
    y = alt.Y("Row:N", sort=list(map(str, grid.index)), title=None,
              axis=alt.Axis(ticks=False, domain=False, labelFontWeight=600))
    tip = [alt.Tooltip("Row:N", title="Year"), alt.Tooltip("Month:N"), alt.Tooltip("Return:Q", format="+.2%" if diff else ".2%")]

    def scale(lim):
        return alt.Scale(domain=[-lim, 0, lim], range=[p["div_neg"], p["div_mid"], p["div_pos"]], clamp=True,
                         interpolate="lab")

    months = long[long["Month"] != "Year"]
    years = long[long["Month"] == "Year"]
    m_lim = 0.03 if diff else 0.06
    y_lim = 0.10 if diff else 0.25
    cells = alt.Chart(months).mark_rect(cornerRadius=3).encode(
        x=x, y=y, color=alt.Color("Return:Q", scale=scale(m_lim), legend=None), tooltip=tip)
    totals = alt.Chart(years).mark_rect(cornerRadius=3, stroke=p["line_strong"], strokeWidth=1).encode(
        x=x, y=y, color=alt.Color("Return:Q", scale=scale(y_lim), legend=None), tooltip=tip)
    m_text = alt.Chart(months).mark_text(fontSize=11, color=p["ink"]).encode(x=x, y=y, text="Label:N", tooltip=tip)
    y_text = alt.Chart(years).mark_text(fontSize=11, color="#ffffff", fontWeight=700).encode(
        x=x, y=y, text="Label:N", tooltip=tip)
    chart = alt.layer(cells, totals, m_text, y_text).resolve_scale(color="independent")
    return style(chart, p, 25 * len(grid))


def histogram(df, p, x_title, x_format, rules=(), height=300, y_title="Share of months"):
    """Overlaid step histograms (one line per series, the first one lightly filled).
    df: columns 'Bin' (bin centre), 'Share', 'Series'. rules: (value, label, colour) vertical markers."""
    order = list(dict.fromkeys(df["Series"]))
    color = alt.Color("Series:N", scale=alt.Scale(domain=order, range=[p["series"][c] for c in order]),
                      legend=alt.Legend(symbolType="stroke"))
    x = alt.X("Bin:Q", title=x_title, axis=alt.Axis(format=x_format, tickCount=8), scale=alt.Scale(zero=False, nice=False))
    y = alt.Y("Share:Q", title=y_title, axis=alt.Axis(format=".0%", tickCount=5))
    tip = [alt.Tooltip("Series:N", title="Portfolio"), alt.Tooltip("Bin:Q", title="Around", format=x_format),
           alt.Tooltip("Share:Q", title=y_title, format=".1%")]
    first = df[df["Series"] == order[0]]
    area = alt.Chart(first).mark_area(interpolate="step", opacity=0.22, color=p["series"][order[0]]).encode(x=x, y=y)
    lines = alt.Chart(df).mark_line(interpolate="step", strokeWidth=2).encode(x=x, y=y, color=color)
    points = alt.Chart(df).mark_point(size=90, opacity=0).encode(x=x, y=y, tooltip=tip)
    layers = [area, lines, points]
    for i, (value, label, col) in enumerate(sorted(rules, key=lambda r: r[0])):
        r = pd.DataFrame({"x": [value], "label": [label]})
        layers.append(alt.Chart(r).mark_rule(color=col, strokeDash=[4, 3], strokeWidth=1.5).encode(
            x="x:Q", tooltip=[alt.Tooltip("label:N", title="Marker"), alt.Tooltip("x:Q", title="Value", format=x_format)]))
        # labels on separate lines (lowest value at the top), right of their line, so they never overlap
        layers.append(alt.Chart(r).mark_text(align="left", dx=5, fontSize=11, fontWeight=600, color=p["ink"]).encode(
            x="x:Q", y=alt.value(8 + 15 * i), text="label:N"))
    return style(alt.layer(*layers), p, height)


def fan_chart(bands, medians, invested, p, name, height=380):
    """Monte Carlo fan (Lecture 5): the 5th-95th and 25th-75th percentile bands of one portfolio's wealth,
    the median of every portfolio, and the money invested (dashed).
    bands: DataFrame indexed by year with columns p5, p25, p50, p75, p95 (the chosen portfolio);
    medians: DataFrame indexed by year, one column per portfolio; invested: Series indexed by year."""
    c = p["series"][name]
    b = bands.rename_axis("Years").reset_index()
    x = alt.X("Years:Q", title="Years from today", axis=alt.Axis(format="d", tickMinStep=1))
    money = alt.Axis(format="$,.0f", tickCount=6)
    outer = alt.Chart(b).mark_area(color=c, opacity=0.16).encode(
        x=x, y=alt.Y("p5:Q", title="Value of the account", axis=money), y2="p95:Q")
    inner = alt.Chart(b).mark_area(color=c, opacity=0.32).encode(x=x, y="p25:Q", y2="p75:Q")
    order = list(medians.columns)
    long = medians.rename_axis("Years").reset_index().melt("Years", var_name="Portfolio", value_name="Median")
    color = alt.Color("Portfolio:N", scale=alt.Scale(domain=order, range=[p["series"][k] for k in order]),
                      legend=alt.Legend(symbolType="stroke", title=None))
    lines = alt.Chart(long).mark_line(strokeWidth=2).encode(
        x=x, y=alt.Y("Median:Q", axis=money), color=color,
        strokeWidth=alt.condition(alt.datum.Portfolio == name, alt.value(2.6), alt.value(1.6)))
    inv = invested.rename("Invested").rename_axis("Years").reset_index()
    inv_line = alt.Chart(inv).mark_line(color=p["muted"], strokeDash=[5, 4], strokeWidth=1.5).encode(x=x, y="Invested:Q")
    wide = b.merge(medians.add_prefix("Median · ").rename_axis("Years").reset_index(), on="Years").merge(inv, on="Years")
    hover = alt.selection_point(nearest=True, on="pointerover", fields=["Years"], empty=False, clear="pointerout")
    tip = ([alt.Tooltip("Years:Q", title="Years from today", format=".2f")]
           + [alt.Tooltip(f"{k}:Q", title=f"{name}: {t}", format="$,.0f") for k, t in
              [("p95", "95th pct"), ("p75", "75th pct"), ("p50", "median"), ("p25", "25th pct"), ("p5", "5th pct")]]
           + [alt.Tooltip(field=f"Median · {k}", type="quantitative", title=f"{k}: median", format="$,.0f")
              for k in order if k != name]
           + [alt.Tooltip("Invested:Q", title="Money invested", format="$,.0f")])
    rule = alt.Chart(wide).mark_rule(color=p["faint"]).encode(
        x="Years:Q", opacity=alt.condition(hover, alt.value(0.8), alt.value(0)), tooltip=tip).add_params(hover)
    return style(alt.layer(outer, inner, inv_line, lines, rule), p, height)
