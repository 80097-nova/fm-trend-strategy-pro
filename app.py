"""Streamlit app for the 2270 Financial Modeling group assignment: professional (fact-sheet) version.

Same calculations as the original app: every number comes from core.py, an exact copy of the original
app's core.py, which mirrors the group's submitted notebook (FM_Group_Project_Final.ipynb).
The extra analyses (Strategy lab, tail risk, monthly returns, Monte Carlo) are in extras.py, which only
builds on core.py. This file reads the user's choices, calls those functions and lays out the results;
ui.py only formats and draws them.
Run locally with:  streamlit run app.py
"""

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

import core
import extras
import ui

# ---------------------------------------------------------------------------
# Settings to fill in before submission
# ---------------------------------------------------------------------------
REPO_URL = "https://github.com/80097-nova/fm-trend-strategy-pro"
APP_URL = "https://fm-trend-strategy-pro.streamlit.app/"
ORIGINAL_APP_URL = "https://fm-trend-strategy.streamlit.app/"
GROUP_NAME = ""     # the group's Moodle name; shown on the "Methodology" tab once filled in
NOTEBOOK = "FM_Group_Project_Final.ipynb"   # the notebook submitted with the prospectus

DATA_DIR = Path(__file__).parent / "data"

st.set_page_config(page_title="Trend-filtered 80/20 portfolio · Backtest report", layout="wide")


# ---------------------------------------------------------------------------
# Data: live download, cached for a day, with the notebook's export as backup
# ---------------------------------------------------------------------------
@st.cache_data(ttl=24 * 3600, show_spinner="Downloading prices from Yahoo Finance and T-bill rates from FRED...")
def get_data():
    try:
        prices, rf_all = core.download_data()
        returns, rf = core.prepare(prices, rf_all)
        source = "live"
    except Exception as err:  # Yahoo or FRED unavailable, or the download failed a data check
        prices, rf_all = core.load_snapshot(DATA_DIR)
        returns, rf = core.prepare(prices, rf_all)
        source = f"backup ({type(err).__name__})"
    return prices, returns, rf, source


@st.cache_data
def engine_ok():
    return core.engine_self_test()


prices, returns, rf, source = get_data()
bt_index = returns.loc[core.BT_START:core.BT_END].index
assert len(bt_index) == 240

try:
    dark = st.context.theme.type == "dark"
except Exception:
    dark = False
P = ui.palette(dark)
st.markdown(ui.css(P), unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Sidebar: the assumptions a user can change (same controls as the original app)
# ---------------------------------------------------------------------------
LAYERS = {
    "Trend score, several horizons (the strategy)": "multi",
    "12-month filter only": "filter12",
    "Off: static 80/20": "static",
}
starts = list(bt_index[: len(bt_index) - 35])     # keep at least 3 years in the window
DEFAULTS = {          # the notebook's settings
    "layer": list(LAYERS)[0],
    "horizons": list(core.LOOKBACKS),
    "cost_bps": int(round(core.COST_BASE * 10_000)),
    "start": starts[0],
    "bench": "Static 80/20",
}
LAB_DEFAULTS = {      # Strategy lab: starts at the notebook's strategy
    "lab_h": list(core.LOOKBACKS), "lab_reb": "Monthly", "lab_cost": int(round(core.COST_BASE * 10_000)),
    **{f"lab_w_{t}": int(round(core.BASE_WEIGHTS[t] * 100)) for t in core.TICKERS},
}
MC_DEFAULTS = {       # Monte Carlo: 10,000 dollars for 10 years, target: double it
    "mc_model": list(extras.MC_MODELS)[0], "mc_years": 10, "mc_start": 10_000, "mc_add": 0,
    "mc_target": 20_000, "mc_loss": 20, "mc_paths": "10,000",
}
for k, v in {**DEFAULTS, **LAB_DEFAULTS, **MC_DEFAULTS}.items():
    st.session_state.setdefault(k, v)


def reset_defaults():
    for k, v in DEFAULTS.items():
        st.session_state[k] = v


def reset_lab():
    for k, v in LAB_DEFAULTS.items():
        st.session_state[k] = v


def reset_mc():
    for k, v in MC_DEFAULTS.items():
        st.session_state[k] = v


sb = st.sidebar
sb.markdown("<div class='sb-title'>Parameters</div><div class='sb-sub'>Every number on the page updates "
            "when you change these.</div>", unsafe_allow_html=True)
sb.markdown("<div class='sb-group'>Strategy</div>", unsafe_allow_html=True)
layer_label = sb.radio("Trend filter", list(LAYERS), key="layer")
layer = LAYERS[layer_label]

horizons = sb.multiselect(
    "Horizons in the trend score (months)",
    options=[1, 3, 6, 12],
    key="horizons",
    disabled=layer != "multi",
    help="Each ETF keeps the share of its base weight equal to the share of these horizons "
         "with a positive past return. The rest goes to T-bills.",
)
if layer == "multi" and not horizons:
    sb.warning("Pick at least one horizon. Using all four.")
    horizons = core.LOOKBACKS

sb.markdown("<div class='sb-group'>Trading costs</div>", unsafe_allow_html=True)
cost_bps = sb.slider(
    "Transaction cost (bps per 100% turnover)", min_value=0, max_value=100, step=5, key="cost_bps",
    help="Charged on every trade of the strategy and of the static 80/20. SPY is buy-and-hold and pays none.",
)

sb.markdown("<div class='sb-group'>Evaluation</div>", unsafe_allow_html=True)
start = sb.select_slider(
    "Start of the evaluation window", options=starts, key="start",
    format_func=lambda d: d.strftime("%b %Y"),
    help="The backtest always runs on the full sample; this only changes the window shown and measured. "
         "Growth is set to 1 in the month before the start.",
)

bench_label = sb.radio(
    "Benchmark for alpha, beta and information ratio", ["Static 80/20", "SPY"], key="bench",
    help="The notebook uses the static 80/20, the client's real alternative, and adds beta against SPY.",
)

is_default = (layer == "multi" and sorted(horizons) == sorted(core.LOOKBACKS) and cost_bps == DEFAULTS["cost_bps"]
              and start == starts[0] and bench_label == "Static 80/20")
sb.button("Reset to the notebook's settings", on_click=reset_defaults, disabled=is_default, width="stretch")
sb.caption("The notebook's settings: all four horizons, 10 bps, window from Jan 2006, "
           "alpha and beta against the static 80/20.")


# ---------------------------------------------------------------------------
# Calculations: all through core.py, on the full 240 months, then cut to the window
# (the same lines as the original app)
# ---------------------------------------------------------------------------
cost = cost_bps / 10_000
w_static = core.static_weights(bt_index)
bt_static = core.backtest(w_static, returns, rf, cost=cost)

if layer == "static":
    w_strat = w_static
elif layer == "filter12":
    w_strat = core.make_weights(prices, [12])
else:
    w_strat = core.make_weights(prices, sorted(horizons))
bt_strat = core.backtest(w_strat, returns, rf, cost=cost)

spy = returns.loc[bt_index, "SPY"]
spy_bt = pd.DataFrame({"gross": spy, "net": spy, "turnover": 0.0})      # buy-and-hold: no trades, no costs

window = slice(start, bt_index[-1])
months = bt_index[bt_index >= start]

# Portfolios that go through the engine (they pay transaction costs), then SPY
engine_weights = {}
if layer != "static":
    engine_weights["Trend strategy"] = w_strat
engine_weights["Static 80/20"] = w_static
results = {name: (bt_strat if name == "Trend strategy" else bt_static).loc[window] for name in engine_weights}
results["SPY"] = spy_bt.loc[window]
series = {name: bt["net"] for name, bt in results.items()}      # what the charts show: net of costs

# Notebook section 7.1: gross against the gross benchmark, net against the net benchmark
bench_bt = results[bench_label]
main_table = pd.DataFrame({
    (name, col.capitalize()): core.summary_row(bt[col], rf, bench_bt[col], spy.loc[window], bt["turnover"])
    for name, bt in results.items()
    for col in ["gross", "net"]
})
if bench_label == "SPY":
    main_table = main_table.drop(index="Beta vs SPY").rename(index=lambda m: m.replace("vs 80/20", "vs SPY"))

METRIC_FORMATS = {      # notebook section 7
    "Annualized average return": "{:.2%}", "CAGR": "{:.2%}", "Volatility": "{:.2%}", "Sharpe": "{:.2f}",
    "Alpha vs 80/20": "{:.2%}", "Beta vs 80/20": "{:.2f}", "IR vs 80/20": "{:.2f}",
    "Alpha vs SPY": "{:.2%}", "Beta vs SPY": "{:.2f}", "IR vs SPY": "{:.2f}",
    "Max drawdown": "{:.1%}", "Annual turnover": "{:.1%}",
}
fmt = ui.fmt


# ---------------------------------------------------------------------------
# Header: report title and the facts of this run
# ---------------------------------------------------------------------------
period = f"{start.strftime('%b %Y')} to {bt_index[-1].strftime('%b %Y')}"
filter_text = {"multi": f"{', '.join(map(str, sorted(horizons)))}-month trend score",
               "filter12": "12-month filter", "static": "Off (static 80/20)"}[layer]
data_text = "Yahoo Finance, FRED (live)" if source == "live" else "Notebook export (backup)"
badge = ("<span class='fs-badge'>Notebook settings</span>" if is_default
         else "<span class='fs-badge custom'>Custom scenario</span>")
facts = [("Evaluation period", f"{period} · {len(months)} months"), ("Trend filter", filter_text),
         ("Transaction cost", f"{cost_bps} bps per 100% turnover"), ("Benchmark", bench_label), ("Data", data_text)]

st.markdown(
    "<div class='fs-head'>"
    "<div class='fs-over'><span>Nova SBE · 2270 Financial Modeling · Group assignment</span>"
    "<span>Backtest report · Monthly · USD</span></div>"
    f"<div class='fs-title-row'><div class='fs-title'>Trend-filtered 80/20 portfolio</div>{badge}</div>"
    "<div class='fs-sub'>A global portfolio of five ETFs (SPY 50%, EFA 20%, EEM 10%, IEF 10%, GLD 10%) that moves "
    "part of an ETF's weight into US T-bills when its price trend turns negative. Change the parameters on the left "
    "to see how the result and the comparison with the benchmarks change.</div>"
    "<div class='fs-facts'>"
    + "".join(f"<div><span class='fs-k'>{k}</span><span class='fs-v'>{v}</span></div>" for k, v in facts)
    + "</div></div>",
    unsafe_allow_html=True,
)
if source != "live":
    st.markdown(
        "<div class='fs-notice'>The live download from Yahoo Finance or FRED failed, so the app is using the "
        f"notebook's saved data (same dates, Dec 2004 to Dec 2025). Reason: {source}.</div>",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Key figures: the strategy (or the 80/20 when the filter is off), net of costs
# ---------------------------------------------------------------------------
lead = "Trend strategy" if layer != "static" else "Static 80/20"
comp = "Static 80/20" if layer != "static" else "SPY"
m, ref = main_table[(lead, "Net")], main_table[(comp, "Net")]
bench_short = "80/20" if bench_label == "Static 80/20" else "SPY"


comp_short = "80/20" if comp == "Static 80/20" else "SPY"


def compare(value, ref_value, ref_name, pattern, better="higher", unit="pp", suffix=True):
    """Sub-lines of a key figure: the comparison's value, then the difference (suffix: add 'vs <name>')."""
    diff = value - ref_value
    diff_text = {"pp": f"{diff * 100:+.2f} pp", "pp1": f"{diff * 100:+.1f} pp", "pp0": f"{diff * 100:+.0f} pp",
                 "usd": f"{'+' if diff >= 0 else '-'}${abs(diff):,.0f}"}.get(unit, f"{diff:+.2f}")
    return (f"{ref_name} {fmt(ref_value, pattern)}<br>"
            f"<b class='{ui.sign_class(diff, better)}'>{diff_text.replace('-', '−')}</b>{f' vs {ref_name}' if suffix else ''}")


def vs(metric, pattern, better="higher", unit="pp"):
    """Key figure sub-lines against the comparison portfolio."""
    return compare(m[metric], ref[metric], comp_short, pattern, better, unit)


st.markdown(
    ui.kpis([
        ("Ann. avg. return", fmt(m["Annualized average return"], "{:.2%}"),
         vs("Annualized average return", "{:.2%}")),
        ("Volatility", fmt(m["Volatility"], "{:.2%}"), vs("Volatility", "{:.2%}", better="lower")),
        ("Sharpe ratio", fmt(m["Sharpe"], "{:.2f}"), vs("Sharpe", "{:.2f}", unit="x")),
        ("Max drawdown", fmt(m["Max drawdown"], "{:.1%}"), vs("Max drawdown", "{:.1%}", unit="pp1")),
        (f"Alpha vs {bench_short}", fmt(m[f"Alpha vs {bench_short}"], "{:.2%}"),
         f"Beta {fmt(m[f'Beta vs {bench_short}'], '{:.2f}')}<br>Information ratio {fmt(m[f'IR vs {bench_short}'], '{:.2f}')}"),
        ("Annual turnover", fmt(m["Annual turnover"], "{:.1%}"), f"{comp_short} {fmt(ref['Annual turnover'], '{:.1%}')}"),
    ]),
    unsafe_allow_html=True,
)
comp_name = "the static 80/20 (net)" if comp == "Static 80/20" else "SPY"
st.markdown(ui.note(f"<b>{lead}</b>, net of {cost_bps} bps, {period}, compared with {comp_name}. Green: better than "
                    f"{comp_name.replace(' (net)', '')}; red: worse."), unsafe_allow_html=True)


def flat(columns):
    """Two-level column names as one line each, e.g. 'Trend strategy · Net' (for CSV files)."""
    return [" · ".join(map(str, c)) for c in columns]


def by_row(formats):
    """Table cell formatter for tables whose rows are metrics."""
    return lambda v, row, col: (fmt(v, formats[row]), "")


_card_ids = iter(range(1000))


def card():
    """A rounded panel around one chart or table (styled in ui.py through its key)."""
    return st.container(border=True, key=f"card{next(_card_ids)}")


tab_perf, tab_risk, tab_costs, tab_pos, tab_lab, tab_mc, tab_about = st.tabs(
    ["Performance", "Risk", "Costs and crises", "Positioning", "Strategy lab", "Monte Carlo", "Methodology"]
)

# ---------------------------------------------------------------------------
# Performance
# ---------------------------------------------------------------------------
with tab_perf:
    growth = pd.DataFrame({name: core.growth_of_one(r) for name, r in series.items()})
    with card():
        c1, c2 = st.columns([5, 1], vertical_alignment="center")
        c1.markdown(ui.section("Cumulative performance", f"Value of 1 invested, {period}"), unsafe_allow_html=True)
        scale = c2.segmented_control("Scale", ["Linear", "Log"], default="Linear", label_visibility="collapsed",
                                     key="scale")
        st.altair_chart(ui.line_chart(growth, P, "Value of 1 invested", ".1f", log=scale == "Log", fill="Trend strategy"),
                        width="stretch", theme=None)
        st.markdown(ui.note(f"Trend strategy and static 80/20 net of {cost_bps} bps; SPY is buy-and-hold."),
                    unsafe_allow_html=True)

    # Notebook section 7.1
    with card():
        st.markdown(ui.section("Performance summary", "Gross and net of transaction costs"), unsafe_allow_html=True)
        st.markdown(ui.table(main_table, by_row(METRIC_FORMATS), key="main", highlight=("Trend strategy",)),
                    unsafe_allow_html=True)
        st.markdown(ui.note(
            f"Net deducts {cost_bps} bps per 100% turnover. Alpha, beta and information ratio are measured against "
            f"{'the static 80/20' if bench_label == 'Static 80/20' else 'SPY'}: gross figures against its gross returns, "
            "net figures against its net returns. SPY is buy-and-hold, so its gross and net returns are the same. "
            "Annualized average return = monthly mean × 12; volatility = monthly standard deviation × √12; "
            "Sharpe ratio uses the 3-month T-bill rate; alpha and beta come from the regression of the excess return "
            "on the benchmark's excess return (alpha × 12, beta not annualized); information ratio = annualized alpha ÷ "
            "annualized standard deviation of the regression residuals. Against itself a benchmark has no residuals, "
            "so its information ratio is shown as –. <b>Same table as section 7.1 of the notebook.</b>"
        ), unsafe_allow_html=True)

    # APP ONLY: calendar-year returns (compounded monthly net returns, as in the notebook's crisis table)
    net = pd.DataFrame(series)
    yearly = ((1 + net).groupby(net.index.year).prod() - 1).T
    n_months = net.groupby(net.index.year).size()
    partial = [y for y in yearly.columns if n_months[y] < 12]
    yearly.columns = [f"{y}*" if y in partial else str(y) for y in yearly.columns]
    if layer != "static":
        yearly.loc["Strategy − 80/20"] = yearly.loc["Trend strategy"] - yearly.loc["Static 80/20"]

    def year_cell(v, row, col):
        if row == "Strategy − 80/20":
            return fmt(v, "{:+.1%}"), ("pos" if v > 5e-4 else "neg" if v < -5e-4 else "")
        return fmt(v, "{:.1%}"), ("neg" if v < 0 else "")

    with card():
        st.markdown(ui.section("Calendar-year returns", f"Net of {cost_bps} bps"), unsafe_allow_html=True)
        n_blocks = -(-yearly.shape[1] // 10)                 # at most 10 years per table, most recent last
        for b in range(n_blocks):
            block = yearly.iloc[:, b * yearly.shape[1] // n_blocks:(b + 1) * yearly.shape[1] // n_blocks]
            st.markdown(ui.table(block, year_cell, key=f"calendar{b}", first_header="Year",
                                 row_class=lambda r: "sum" if r == "Strategy − 80/20" else ""), unsafe_allow_html=True)
        foot = (f"* Part of the year only: from {start.strftime('%b %Y')}. " if partial else "")
        st.markdown(ui.note(foot + "Each year's monthly net returns compounded; negative years in red."),
                    unsafe_allow_html=True)

    # APP ONLY: monthly returns heatmap (extras.monthly_grid), the fund fact-sheet view
    heat_options = list(series) + (["Strategy − 80/20"] if layer != "static" else [])
    with card():
        c1, c2 = st.columns([3, 2], vertical_alignment="center")
        c1.markdown(ui.section("Monthly returns", f"Net of {cost_bps} bps · {period}"), unsafe_allow_html=True)
        heat_pick = c2.segmented_control("Portfolio", heat_options, default=heat_options[0], key="heat",
                                         label_visibility="collapsed") or heat_options[0]
        heat_diff = heat_pick == "Strategy − 80/20"
        if heat_diff:
            grid = extras.monthly_grid(series["Trend strategy"]) - extras.monthly_grid(series["Static 80/20"])
        else:
            grid = extras.monthly_grid(series[heat_pick])
        grid.index = [f"{y}*" if y in partial else str(y) for y in grid.index]
        st.altair_chart(ui.heatmap(grid, P, diff=heat_diff), width="stretch", theme=None)
        st.markdown(ui.note(
            ("Each cell: the trend strategy's monthly net return minus the static 80/20's; blue: the strategy did "
             "better, red: worse. Year: difference of the two calendar-year returns (as in the table above)."
             if heat_diff else
             "Each cell: the monthly net return; blue: a gain, red: a loss, the stronger the colour the larger the "
             "move. Year: the months compounded (same as the calendar-year table above), on a wider colour scale.")
            + (f" * Part of the year only: from {start.strftime('%b %Y')}." if partial else "")
            + " Hover over a cell for the exact value."), unsafe_allow_html=True)

    d1, d2, _ = st.columns([1, 1, 2])
    d1.download_button("Summary table (CSV)", main_table.set_axis(flat(main_table.columns), axis=1).to_csv(),
                       file_name="performance_summary.csv", mime="text/csv", width="stretch")
    d2.download_button("Monthly net returns (CSV)", net.rename_axis("Month").to_csv(),
                       file_name="monthly_net_returns.csv", mime="text/csv", width="stretch")
    with st.expander("Monthly values behind the chart"):
        st.dataframe(growth.style.format("{:.3f}"), width="stretch")

# ---------------------------------------------------------------------------
# Risk
# ---------------------------------------------------------------------------
with tab_risk:
    dd = pd.DataFrame({name: core.drawdown_path(r) for name, r in series.items()})
    with card():
        st.markdown(ui.section("Drawdown", "Fall from the previous peak, net of costs"), unsafe_allow_html=True)
        st.altair_chart(ui.line_chart(dd, P, "Drawdown", ".0%", height=320, zero_rule=True), width="stretch",
                        theme=None)

    # APP ONLY: dates of the largest fall (the depth is the notebook's max drawdown)
    rows = {}
    for name, r in series.items():
        value = core.growth_of_one(r)
        trough = dd[name].idxmin()
        peak = value.loc[:trough].idxmax()
        after = value.loc[trough:]
        back = after[after >= value.loc[peak]]
        rows[name] = {
            "Max drawdown": dd[name].min(),
            "Peak": peak.strftime("%b %Y"),
            "Month of the low": trough.strftime("%b %Y"),
            "Back at the peak": back.index[0].strftime("%b %Y") if len(back) else "Not yet",
            "Months below the peak": (f"{len(value.loc[peak:back.index[0]]) - 1}" if len(back)
                                      else f"{len(value.loc[peak:]) - 1}+"),
        }
    lows = pd.DataFrame(rows).T
    with card():
        st.markdown(ui.section("Largest drawdown", "Net of costs"), unsafe_allow_html=True)
        st.markdown(ui.table(lows, lambda v, row, col: (fmt(v, "{:.1%}") if col == "Max drawdown" else str(v), ""),
                             key="drawdowns", first_header="Portfolio"), unsafe_allow_html=True)
        st.markdown(ui.note("How far each portfolio fell below its highest earlier value. Peak: the month of that "
                            "highest value; back at the peak: the first month the value was at least as high again."),
                    unsafe_allow_html=True)

    # APP ONLY: tail risk of the monthly net returns (extras.tail_risk)
    tail = pd.DataFrame({name: extras.tail_risk(r) for name, r in series.items()})
    TAIL_FORMATS = {k: "{:.2%}" for k in tail.index} | {"Months with a gain": "{:.0%}", "Skewness": "{:.2f}",
                                                         "Excess kurtosis": "{:.2f}"}
    t_left, t_right = st.columns([6, 5])
    with t_left, card():
        st.markdown(ui.section("Tail risk", f"Monthly net returns · {period}"), unsafe_allow_html=True)
        st.markdown(ui.table(tail, lambda v, row, col: (fmt(v, TAIL_FORMATS[row]), ""), key="tailrisk",
                             first_header="One month", highlight=("Trend strategy",),
                             row_class=lambda r: "sum" if r in ("VaR 95%, normal", "Worst month") else ""),
                    unsafe_allow_html=True)
        st.markdown(ui.note(
            "<b>VaR 95%</b> (value at risk): in 5% of the months the return was at or below this; <b>CVaR 95%</b> "
            "(expected shortfall): the average return in those worst 5% of months. The same at 99% (the worst 1%). "
            "Historical: from the actual months; normal: mean − 1.645 (or 2.326) × standard deviation, as if "
            "returns were normal. A historical VaR below the normal one, negative skewness and positive excess "
            "kurtosis mean fatter loss tails than the normal distribution assumes."), unsafe_allow_html=True)
    with t_right, card():
        st.markdown(ui.section("Distribution of monthly returns", "Dashed: historical VaR 95%"), unsafe_allow_html=True)
        dist_names = [n for n in series if n != "SPY"] if len(series) > 2 else list(series)
        lo = np.floor(min(series[n].min() for n in dist_names) * 100) / 100
        hi = np.ceil(max(series[n].max() for n in dist_names) * 100) / 100
        edges = np.arange(lo, hi + 0.01 + 1e-9, 0.01)
        dist = pd.concat([pd.DataFrame({"Bin": (edges[:-1] + edges[1:]) / 2,
                                        "Share": np.histogram(series[n], bins=edges)[0] / len(series[n]),
                                        "Series": n}) for n in dist_names], ignore_index=True)
        rules = [(tail.loc["VaR 95%, historical", n], f"VaR 95% {fmt(tail.loc['VaR 95%, historical', n], '{:.1%}')}",
                  P["series"][n]) for n in dist_names]
        st.altair_chart(ui.histogram(dist, P, "Monthly net return (1% bins)", ".0%", rules=rules, height=400),
                        width="stretch", theme=None)
        st.markdown(ui.note("Share of the months whose net return fell in each 1% band."
                            + (" SPY is left out to keep the chart readable; its figures are in the table."
                               if len(series) > 2 else "")), unsafe_allow_html=True)

    # APP ONLY: the worst months, and what the other portfolios did in the same month
    with card():
        c1, c2 = st.columns([3, 2], vertical_alignment="center")
        c1.markdown(ui.section("Worst months", "The 10 worst months of the portfolio picked on the right, net of costs"),
                    unsafe_allow_html=True)
        rank_by = c2.segmented_control("Rank by", list(series), default="Static 80/20", key="worst_by",
                                       label_visibility="collapsed") or "Static 80/20"
        nets_w = pd.DataFrame(series)
        worst = nets_w.loc[nets_w[rank_by].nsmallest(10).index]
        if layer != "static":
            worst["Strategy − 80/20"] = worst["Trend strategy"] - worst["Static 80/20"]
            worst["Strategy in T-bills"] = bt_strat["cash_w"].loc[worst.index]
        worst.index = worst.index.strftime("%b %Y")

        def worst_cell(v, row, col):
            if col == "Strategy − 80/20":
                return fmt(v, "{:+.1%}"), ("pos" if v > 5e-4 else "neg" if v < -5e-4 else "")
            if col == "Strategy in T-bills":
                return fmt(v, "{:.0%}"), ""
            return fmt(v, "{:.1%}"), ("neg" if v < 0 else "")

        st.markdown(ui.table(worst, worst_cell, key="worstmonths", first_header="Month",
                             highlight=(rank_by,)), unsafe_allow_html=True)
        st.markdown(ui.note("Each row is one month, worst first, ranked by the shaded column. The other columns show "
                            "what the other portfolios returned in that same month."
                            + (" Strategy in T-bills: the share the strategy held in T-bills during that month (its "
                               "trend score had already moved it out of the falling ETFs)." if layer != "static" else "")),
                    unsafe_allow_html=True)

    # APP ONLY: every drawdown episode and how long it took to recover (extras.drawdown_episodes)
    with card():
        c1, c2 = st.columns([3, 2], vertical_alignment="center")
        c1.markdown(ui.section("Drawdowns and recovery", "The 5 deepest falls of the portfolio picked on the right"),
                    unsafe_allow_html=True)
        ep_pick = c2.segmented_control("Portfolio", list(series), default=list(series)[0], key="episodes_by",
                                       label_visibility="collapsed") or list(series)[0]
        episodes = extras.drawdown_episodes(series[ep_pick]).head(5)
        if episodes.empty:
            st.markdown(ui.note("This portfolio never fell below an earlier high in the window."), unsafe_allow_html=True)
        else:
            open_ep = episodes["Recovered"].isna()
            ep_table = pd.DataFrame({
                "Depth": episodes["Depth"],
                "Peak": episodes["Peak"].dt.strftime("%b %Y"),
                "Low": episodes["Low"].dt.strftime("%b %Y"),
                "Back at the peak": [("Not yet" if o else d.strftime("%b %Y")) for o, d in zip(open_ep, episodes["Recovered"])],
                "Months to the low": episodes["Months to the low"].astype(int).astype(str),
                "Months to recover": [(f"{int(om - tl)}+" if o else str(int(mr))) for o, om, tl, mr in
                                      zip(open_ep, episodes["Open months"], episodes["Months to the low"],
                                          episodes["Months to recover"].fillna(0))],
                "Months below the peak": [(f"{int(om)}+" if o else str(int(mb))) for o, om, mb in
                                          zip(open_ep, episodes["Open months"], episodes["Months below the peak"].fillna(0))],
            })
            ep_table.index = [f"{i + 1}" for i in range(len(ep_table))]
            st.markdown(ui.table(ep_table, lambda v, row, col: (fmt(v, "{:.1%}") if col == "Depth" else str(v), ""),
                                 key="episodes", first_header="Rank"), unsafe_allow_html=True)
            st.markdown(ui.note("Each fall below an earlier high, deepest first. Months to the low: from the peak to the "
                                "lowest month; months to recover: from the low until the value is back at the peak; "
                                "months below the peak: the whole episode (as in the table above). “+”: not recovered "
                                "by the end of the window."), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Costs and crises (notebook sections 6.1 to 6.4)
# ---------------------------------------------------------------------------
with tab_costs:
    # Notebook section 6.1
    tt = core.turnover_table({n: results[n] for n in engine_weights}, cost=cost)
    tt = tt.rename(columns={"Annual cost drag": f"Annual cost drag at {cost_bps} bps"})
    tt_fmt = {"Annual turnover": "{:.1%}", "Months with trading": "{:d}", tt.columns[2]: "{:.2%}"}
    left_c, right_c = st.columns([7, 6])
    with left_c, card():
        st.markdown(ui.section("Annual turnover", "Notebook section 6.1"), unsafe_allow_html=True)
        short = {"Annual turnover": "Turnover / year", "Months with trading": "Months traded",
                 tt.columns[2]: f"Cost drag / year at {cost_bps} bps"}           # shorter headers, same numbers
        st.markdown(ui.table(tt.rename(columns=short), lambda v, row, col: (fmt(v, tt_fmt[{v2: k for k, v2 in short.items()}[col]]), ""),
                             key="turnover", first_header="Portfolio"), unsafe_allow_html=True)
        st.markdown(ui.note("Annual turnover = average monthly turnover × 12: the sum over the 5 ETFs of |target "
                            "weight − weight after price drift|. Moving in and out of T-bills is free; the first "
                            "purchase is not counted."), unsafe_allow_html=True)

    # Notebook section 6.3
    with right_c, card():
        st.markdown(ui.section("Breakeven cost vs the static 80/20", "Notebook section 6.3"), unsafe_allow_html=True)
        if layer == "static":
            st.markdown(ui.note("With the trend filter off there is nothing to compare: the portfolio is the static "
                                "80/20."), unsafe_allow_html=True)
        else:
            be = core.breakeven_costs(w_strat, w_static, returns, rf, months=months)
            st.markdown(ui.kpis([
                (k.replace(" (bps)", ""), v if isinstance(v, str) else f"{v:.1f} bps", f"Assumed cost: {cost_bps} bps")
                for k, v in be.items()], cls="n2 flat"), unsafe_allow_html=True)
            st.markdown(ui.note("The cost per 100% turnover, paid by both portfolios, at which the strategy stops "
                                "beating the 80/20: on average return (exact, since net return is linear in the cost) "
                                "and on the Sharpe ratio (found numerically between 0 and 1,000 bps)."),
                        unsafe_allow_html=True)

    # Notebook section 6.2
    ct = core.cost_sensitivity(engine_weights, returns, rf, spy, months=months)
    with card():
        st.markdown(ui.section("Sensitivity to transaction costs", "Notebook section 6.2"), unsafe_allow_html=True)
        st.markdown(ui.table(
            ct, lambda v, row, col: (fmt(v, "{:.2%}" if col[1] == "Return" else "{:.2f}"), ""), key="costs",
            first_header="Cost (bps)", highlight=("Trend strategy",),
            row_class=lambda r: "rowhl" if r == cost_bps else ""), unsafe_allow_html=True)
        st.markdown(ui.note("Net annualized average return and net Sharpe ratio for each cost level, per 100% turnover. "
                            "SPY is buy-and-hold, so it pays no costs." +
                            (" The highlighted row is the cost chosen on the left." if cost_bps in core.COST_GRID_BPS
                             else "")), unsafe_allow_html=True)

    # Notebook section 6.4
    with card():
        st.markdown(ui.section("Crisis years", "Notebook section 6.4"), unsafe_allow_html=True)
        crises = core.crisis_table(series)
        if crises.empty:
            st.markdown(ui.note("None of the crisis years (2008, 2020, 2022) is fully inside the evaluation window."),
                        unsafe_allow_html=True)
        else:
            wide = crises.unstack("Portfolio")                       # rows: years; columns: (metric, portfolio)
            wide = wide.swaplevel(axis=1)[[(n, c) for n in series for c in crises.columns]]
            wide = wide.rename(columns={"Calendar-year return": "Return", "Max drawdown in year": "Max drawdown"},
                               level=1)
            st.markdown(ui.table(wide, lambda v, row, col: (fmt(v, "{:.1%}"), "neg" if col[1] == "Return" and v < 0
                                                            else ""),
                                 key="crises", first_header="Year", highlight=("Trend strategy",)),
                        unsafe_allow_html=True)
            st.markdown(ui.note("For each calendar year: the total return and the largest fall from a peak within the "
                                f"year (value set to 1 at the start of the year). Net of {cost_bps} bps; SPY is "
                                "buy-and-hold. The notebook's tables in sections 6.1 to 6.4 also show the 12-month "
                                "filter: choose “12-month filter only” on the left to see its numbers."),
                        unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Positioning (notebook section 4.1)
# ---------------------------------------------------------------------------
with tab_pos:
    if layer == "static":
        st.markdown(ui.note("With the trend filter off, the portfolio holds the base weights every month and never "
                            "holds T-bills."), unsafe_allow_html=True)
    else:
        exposure = w_strat.loc[window].assign(**{"T-bills": 1 - w_strat.loc[window].sum(axis=1)})
        cash = exposure["T-bills"]
        st.markdown(ui.kpis([
            ("Average share in T-bills", fmt(cash.mean(), "{:.0%}"), period),
            ("Highest share in T-bills", fmt(cash.max(), "{:.0%}"), cash.idxmax().strftime("%b %Y")),
            ("Fully invested", f"{(cash < 1e-12).mean():.0%} of months", f"{int((cash < 1e-12).sum())} of {len(cash)}"),
        ], cls="n3"), unsafe_allow_html=True)
        with card():
            st.markdown(ui.section("Allocation through time", "Share in each ETF and in T-bills, month by month"),
                        unsafe_allow_html=True)
            st.altair_chart(ui.exposure_chart(exposure, P), width="stretch", theme=None)
            st.markdown(ui.note("Each ETF holds its base weight × its trend score; the area on top is held in "
                                "T-bills. A large T-bill area means most ETFs were in a downtrend."),
                        unsafe_allow_html=True)

        last = w_strat.loc[window].iloc[-1]
        held = pd.concat([last, pd.Series({"T-bills": 1 - last.sum()})])
        base_w = pd.concat([core.BASE_WEIGHTS, pd.Series({"T-bills": 0.0})])
        last_month = w_strat.loc[window].index[-1].strftime("%b %Y")
        alloc = pd.DataFrame({"Base weight": base_w, "Average held": exposure.mean(),
                              f"Held in {last_month}": held, "Difference from base": held - base_w})

        def alloc_cell(v, row, col):
            if col == "Difference from base":
                return (fmt(v, "{:+.1%}"), "neg" if v < 0 else "") if abs(v) >= 5e-4 else ("0.0%", "")
            return fmt(v, "{:.1%}"), ""

        with card():
            st.markdown(ui.section("Allocation", f"Last month of the window: {last_month}"), unsafe_allow_html=True)
            st.markdown(ui.table(alloc, alloc_cell, key="allocation", first_header="Holding",
                                 row_class=lambda r: "sum" if r == "T-bills" else ""), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Strategy lab (APP ONLY): design a variant and see the results at once
# ---------------------------------------------------------------------------
def lab_run(lookbacks, weights, every, cost, prices=prices, returns=returns, rf=rf):
    """The lab variant through the notebook's backtest engine (full 240 months): extras.lab_backtest."""
    return extras.lab_backtest(prices, returns, rf, sorted(lookbacks), pd.Series(dict(weights)), every, cost)


ROB_COLS = {"Annualized average return": "Return", "Volatility": "Volatility", "Sharpe": "Sharpe",
            "Max drawdown": "Max DD", "Annual turnover": "Turnover"}


@st.cache_data(show_spinner="Running the lab...", max_entries=300)
def lab_results(prices, returns, rf, lab_h, lab_items, every, lab_c, start):
    """Everything the lab tab shows, for one set of lab settings (cached: the page stays fast)."""
    bt_idx = returns.loc[core.BT_START:core.BT_END].index
    win = slice(start, bt_idx[-1])
    spy_w = returns.loc[bt_idx, "SPY"].loc[win]

    def run(h, items, e):
        return lab_run(h, items, e, lab_c, prices, returns, rf).loc[win]

    bts = {
        "Your variant": run(lab_h, lab_items, every),
        "Your mix, no filter": run([], lab_items, every),
        "Notebook strategy": run(core.LOOKBACKS, BASE_ITEMS, 1),
        "Static 80/20": run([], BASE_ITEMS, 1),
    }
    bench = bts["Static 80/20"]["net"]
    table = pd.DataFrame({n: core.summary_row(bt["net"], rf, bench, spy_w, bt["turnover"]) for n, bt in bts.items()})

    def rob_row(bt):
        row = core.summary_row(bt["net"], rf, bench, spy_w, bt["turnover"])
        return {short: row[k] for k, short in ROB_COLS.items()}

    by_h = pd.DataFrame({", ".join(map(str, hs)) + (" (notebook)" if hs == core.LOOKBACKS else ""):
                         rob_row(run(hs, lab_items, every)) for hs in extras.horizon_sets()}).T
    by_r = pd.DataFrame({name: rob_row(run(lab_h, lab_items, e)) for name, e in extras.REBALANCING.items()}).T
    growth = pd.DataFrame({n: core.growth_of_one(bts[n]["net"]) for n in ["Your variant", "Notebook strategy",
                                                                           "Static 80/20"]})
    return table, by_h, by_r, growth


TICKER_NAMES = {"SPY": "SPY · US stocks", "EFA": "EFA · developed ex-US", "EEM": "EEM · emerging markets",
                "IEF": "IEF · US Treasuries 7–10y", "GLD": "GLD · gold"}
BASE_ITEMS = tuple((t, float(core.BASE_WEIGHTS[t])) for t in core.TICKERS)

with tab_lab:
    with card():
        st.markdown(ui.section("Design your own variant", "Every figure in this tab updates as you change these"),
                    unsafe_allow_html=True)
        c1, c2, c3 = st.columns([4, 5, 4], gap="large")
        lab_h = c1.pills("Horizons in the trend score (months)", [1, 3, 6, 12], selection_mode="multi", key="lab_h",
                         help="Each ETF keeps the share of its base weight equal to the share of these horizons with a "
                              "positive past return; the rest goes to T-bills. Pick none to switch the filter off.")
        lab_reb = c2.segmented_control(
            "Rebalancing", list(extras.REBALANCING), key="lab_reb",
            help="How often the portfolio trades and the trend score is updated. Between trades nothing is bought or "
                 "sold and the holdings drift with prices (as in the notebook's quarterly test, section 8).",
        ) or "Monthly"
        lab_cost = c3.slider("Transaction cost (bps per 100% turnover)", 0, 100, step=5, key="lab_cost",
                             help="Paid by every portfolio in this tab, including the notebook strategy shown for "
                                  "comparison.")
        st.markdown("<div class='fs-sub-h'>Base weights (%)</div>", unsafe_allow_html=True)
        wcols = st.columns(5)
        raw_w = {t: wcols[i].slider(TICKER_NAMES[t], 0, 100, step=5, key=f"lab_w_{t}") for i, t in enumerate(core.TICKERS)}
        total_w = sum(raw_w.values())
        if total_w == 0:
            lab_w = core.BASE_WEIGHTS.copy()
            w_text = "<span class='fs-chip warn'>All weights are 0: using the notebook's weights</span>"
        else:
            lab_w = pd.Series(raw_w, dtype=float) / total_w
            w_text = (f"<span class='fs-chip{' warn' if total_w != 100 else ''}'>Total {total_w}%"
                      f"{' → scaled to 100%' if total_w != 100 else ''}</span>")
        eq_share = lab_w[["SPY", "EFA", "EEM"]].sum()
        lab_default = (sorted(lab_h) == sorted(core.LOOKBACKS) and lab_reb == "Monthly"
                       and lab_cost == LAB_DEFAULTS["lab_cost"]
                       and all(raw_w[t] == LAB_DEFAULTS[f"lab_w_{t}"] for t in core.TICKERS))
        i1, i2 = st.columns([4, 1], vertical_alignment="center")
        i1.markdown(f"<div class='fs-inline'>{w_text}<span class='fs-chip'>Stocks {fmt(eq_share, '{:.0%}')} · "
                    f"bonds and gold {fmt(1 - eq_share, '{:.0%}')}</span>"
                    f"<span>{'Filter: ' + ', '.join(map(str, sorted(lab_h))) + ' months' if lab_h else 'No trend filter'}"
                    f" · {lab_reb.lower()} trading · {lab_cost} bps</span></div>", unsafe_allow_html=True)
        i2.button("Reset the lab", on_click=reset_lab, disabled=lab_default, width="stretch",
                  help="Back to the notebook's strategy: all four horizons, the notebook's weights, monthly, 10 bps.")

    lab_c = lab_cost / 10_000
    every = extras.REBALANCING[lab_reb]
    lab_items = tuple((t, float(lab_w[t])) for t in core.TICKERS)
    lab_table, by_h, by_r, lab_growth = lab_results(prices, returns, rf, tuple(sorted(lab_h)), lab_items, every,
                                                    lab_c, start)
    lv, ln = lab_table["Your variant"], lab_table["Notebook strategy"]

    def lab_vs(metric, pattern, better="higher", unit="pp"):
        return compare(lv[metric], ln[metric], "Notebook", pattern, better, unit, suffix=False)

    st.markdown(ui.kpis([
        ("Ann. avg. return", fmt(lv["Annualized average return"], "{:.2%}"), lab_vs("Annualized average return", "{:.2%}")),
        ("Volatility", fmt(lv["Volatility"], "{:.2%}"), lab_vs("Volatility", "{:.2%}", better="lower")),
        ("Sharpe ratio", fmt(lv["Sharpe"], "{:.2f}"), lab_vs("Sharpe", "{:.2f}", unit="x")),
        ("Max drawdown", fmt(lv["Max drawdown"], "{:.1%}"), lab_vs("Max drawdown", "{:.1%}", unit="pp1")),
        ("Alpha vs 80/20", fmt(lv["Alpha vs 80/20"], "{:.2%}"), lab_vs("Alpha vs 80/20", "{:.2%}")),
        ("Annual turnover", fmt(lv["Annual turnover"], "{:.1%}"), lab_vs("Annual turnover", "{:.1%}", better="lower", unit="pp1")),
    ]), unsafe_allow_html=True)
    st.markdown(ui.note(f"<b>Your variant</b>, net of {lab_cost} bps, {period}, compared with the notebook strategy at "
                        "the same cost. Green: better than the notebook strategy; red: worse."
                        + (" With these settings the variant <b>is</b> the notebook strategy." if (
                            sorted(lab_h) == sorted(core.LOOKBACKS) and lab_reb == "Monthly"
                            and lab_items == BASE_ITEMS) else "")), unsafe_allow_html=True)

    with card():
        st.markdown(ui.section("Cumulative performance", f"Value of 1 invested, net of {lab_cost} bps · {period}"),
                    unsafe_allow_html=True)
        st.altair_chart(ui.line_chart(lab_growth, P, "Value of 1 invested", ".1f", fill="Your variant"),
                        width="stretch", theme=None)

    with card():
        st.markdown(ui.section("Your variant against the notebook", f"Net of {lab_cost} bps · {period}"),
                    unsafe_allow_html=True)
        st.markdown(ui.table(lab_table, by_row(METRIC_FORMATS), key="lab", highlight=("Your variant",)),
                    unsafe_allow_html=True)
        st.markdown(ui.note("Your mix, no filter: your base weights and rebalancing without the trend filter, so the "
                            "difference to your variant is what the filter adds. Alpha, beta and information ratio are "
                            "measured against the static 80/20 (net), as in the notebook. Same formulas as the "
                            "Performance tab."), unsafe_allow_html=True)

    # Robustness: every horizon combination and every rebalancing frequency, with the other lab settings
    def rob_cell(v, row, col):
        return fmt(v, {"Return": "{:.2%}", "Volatility": "{:.2%}", "Sharpe": "{:.2f}", "Max DD": "{:.1%}",
                       "Turnover": "{:.0%}"}[col]), ""

    chosen_h = ", ".join(map(str, sorted(lab_h))) + (" (notebook)" if sorted(lab_h) == core.LOOKBACKS else "")
    with card():
        st.markdown(ui.section("Rebalancing frequency", f"Your horizons and weights · {lab_cost} bps"),
                    unsafe_allow_html=True)
        st.markdown(ui.table(by_r, rob_cell, key="lab_rebalancing", first_header="Trading",
                             row_class=lambda r: "rowhl" if r == lab_reb else ""), unsafe_allow_html=True)
        st.markdown(ui.note("Trading less often saves costs, but the trend score reacts later. The highlighted row is "
                            "your choice."), unsafe_allow_html=True)
    with card():
        st.markdown(ui.section("Every combination of horizons", f"Your weights · {lab_reb.lower()} · {lab_cost} bps"),
                    unsafe_allow_html=True)
        st.markdown(ui.table(by_h, rob_cell, key="lab_horizons", first_header="Horizons (months)",
                             row_class=lambda r: "rowhl" if r == chosen_h else ""), unsafe_allow_html=True)
        st.markdown(ui.note("All 15 sets of horizons, net of costs; the highlighted row is your choice. A rule whose "
                            "result depends on one lucky choice of horizon is fragile; similar rows mean a robust rule. "
                            "At the notebook's settings (10 bps, window from Jan 2006) the rows 12; 3, 6, 12; and 1, 3, 6, "
                            "12, and the Quarterly row above, are the notebook's robustness table (section 8.1)."),
                    unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Monte Carlo projection (APP ONLY, the method of Lecture 5)
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner="Simulating 10,000 futures...", max_entries=60)
def mc_run(history, years, start_value, monthly_add, target, loss, model, n_paths):
    return extras.monte_carlo(history, years, start_value, monthly_add, target, loss, model, n_paths)


PATHS = {"1,000": 1_000, "10,000": 10_000, "20,000": 20_000}

with tab_mc:
    with card():
        st.markdown(ui.section("Simulation settings", "Lecture 5 method · every portfolio is simulated in the same "
                                                      "random worlds"), unsafe_allow_html=True)
        c1, c2, c3, c4 = st.columns(4, gap="medium")
        mc_model_label = c1.selectbox(
            "Model for future monthly returns", list(extras.MC_MODELS), key="mc_model",
            help="Historical months: each future month is a randomly drawn past month (keeps fat tails, no "
                 "distribution assumed). 12-month blocks: runs of 12 past months (also keeps crises and trends "
                 "together). Normal: as in Lecture 5, with the past monthly means, volatilities and correlations.")
        mc_years = c2.slider("Horizon (years)", 1, 30, key="mc_years")
        mc_start = c3.number_input("Starting amount ($)", min_value=0, max_value=100_000_000, step=1_000, key="mc_start")
        mc_add = c4.number_input("Monthly contribution ($)", min_value=0, max_value=1_000_000, step=100, key="mc_add",
                                 help="Added at the start of every month, as in Lecture 5's saving plan.")
        d1, d2, d3, d4 = st.columns(4, gap="medium", vertical_alignment="bottom")
        mc_target = d1.number_input("Target value ($)", min_value=0, max_value=1_000_000_000, step=1_000, key="mc_target")
        mc_loss = d2.slider("Loss threshold (%)", 5, 50, step=5, key="mc_loss",
                            help="Used for the chance of ending this much below the money invested, and of a fall "
                                 "this deep from a previous high at some point along the way.")
        mc_paths_label = d3.segmented_control("Simulated paths", list(PATHS), key="mc_paths") or "10,000"
        mc_is_default = all(st.session_state[k] == v for k, v in MC_DEFAULTS.items())
        d4.button("Reset the simulation", on_click=reset_mc, disabled=mc_is_default, width="stretch")

    history = pd.DataFrame(series)
    if mc_start + mc_add == 0:
        st.markdown(ui.note("Enter a starting amount or a monthly contribution to run the simulation."),
                    unsafe_allow_html=True)
    else:
        n_paths = PATHS[mc_paths_label]
        mc_model = extras.MC_MODELS[mc_model_label]
        loss = mc_loss / 100
        sim = mc_run(history, mc_years, float(mc_start), float(mc_add), float(mc_target), loss, mc_model, n_paths)
        mc_stats = pd.DataFrame({n: r["stats"] for n, r in sim.items()})
        a, b = mc_stats[lead], mc_stats[comp]
        invested_end = mc_start + mc_add * 12 * mc_years
        yrs = f"{mc_years} year{'s' if mc_years > 1 else ''}"

        def mc_vs(metric, pattern, better="higher", unit="pp0"):
            return compare(a[metric], b[metric], comp_short, pattern, better, unit)

        st.markdown(ui.kpis([
            (f"Median value in {yrs}", f"${a['Median value']:,.0f}", mc_vs("Median value", "${:,.0f}", unit="usd")),
            (f"Chance of reaching ${mc_target:,.0f}", fmt(a["Chance of reaching the target"], "{:.0%}"),
             mc_vs("Chance of reaching the target", "{:.0%}")),
            (f"Chance of ending {mc_loss}% down", fmt(a["Chance of ending more than X down"], "{:.1%}"),
             mc_vs("Chance of ending more than X down", "{:.1%}", better="lower", unit="pp1")),
            (f"Chance of a {mc_loss}% fall on the way", fmt(a["Chance of a fall of X along the way"], "{:.0%}"),
             mc_vs("Chance of a fall of X along the way", "{:.0%}", better="lower")),
            ("Bad case (5th percentile)", f"${a['5th percentile (bad case)']:,.0f}",
             mc_vs("5th percentile (bad case)", "${:,.0f}", unit="usd")),
            ("Median return per year", fmt(a["Median return per year"], "{:.2%}"),
             mc_vs("Median return per year", "{:.2%}", unit="pp")),
        ]), unsafe_allow_html=True)
        st.markdown(ui.note(f"<b>{lead}</b> after {yrs}, {n_paths:,} simulated paths, compared with "
                            f"{'the static 80/20' if comp == 'Static 80/20' else 'SPY'} in the same paths. Money invested: "
                            f"${invested_end:,.0f}. Green: better than {comp_short}; red: worse."),
                    unsafe_allow_html=True)

        with card():
            c1, c2 = st.columns([3, 2], vertical_alignment="center")
            c1.markdown(ui.section("Range of outcomes", "Shaded: 5th–95th and 25th–75th percentile; lines: medians"),
                        unsafe_allow_html=True)
            fan_pick = c2.segmented_control("Fan for", list(series), default=lead, key="fan_for",
                                            label_visibility="collapsed") or lead
            yrs_axis = np.arange(mc_years * 12 + 1) / 12
            bands = pd.DataFrame(sim[fan_pick]["bands"].T, index=yrs_axis, columns=["p5", "p25", "p50", "p75", "p95"])
            medians = pd.DataFrame({n: r["bands"][2] for n, r in sim.items()}, index=yrs_axis)
            invested = pd.Series(sim[lead]["invested"], index=yrs_axis)
            st.altair_chart(ui.fan_chart(bands, medians, invested, P, fan_pick), width="stretch", theme=None)
            st.markdown(ui.note(f"The shaded fan is {fan_pick}: in 90% of the simulated paths the account ends inside the "
                                "light band, in half of them inside the dark band. Dashed: the money invested. Hover "
                                "for the values in any month."), unsafe_allow_html=True)

        m_left, m_right = st.columns([6, 7])
        with m_left, card():
            st.markdown(ui.section(f"Value after {yrs}", "Share of the simulated paths"), unsafe_allow_html=True)
            finals = {n: r["final"] for n, r in sim.items()}
            f_lo = min(np.percentile(v, 0.5) for v in finals.values())
            f_hi = max(np.percentile(v, 99) for v in finals.values())
            f_edges = np.linspace(f_lo, f_hi, 46)
            f_dist = pd.concat([pd.DataFrame({"Bin": (f_edges[:-1] + f_edges[1:]) / 2,
                                              "Share": np.histogram(np.clip(v, f_lo, f_hi), bins=f_edges)[0] / len(v),
                                              "Series": n}) for n, v in finals.items()], ignore_index=True)
            f_rules = [(float(mc_target), "Target", P["accent"])]
            if invested_end != mc_target:
                f_rules.append((float(invested_end), "Invested", P["muted"]))
            st.altair_chart(ui.histogram(f_dist, P, "Value of the account", "$,.0f", rules=f_rules, height=440,
                                         y_title="Share of paths"), width="stretch", theme=None)
            st.markdown(ui.note("The few paths beyond the 99th percentile are counted in the last bar."),
                        unsafe_allow_html=True)
        with m_right, card():
            st.markdown(ui.section("Simulation summary", f"After {yrs} · {n_paths:,} paths"), unsafe_allow_html=True)
            mc_show = mc_stats.rename(index={
                "Chance of reaching the target": f"Chance of reaching ${mc_target:,.0f}",
                "Chance of ending more than X down": f"Chance of ending more than {mc_loss}% down",
                "Chance of a fall of X along the way": f"Chance of a {mc_loss}% fall along the way",
            })
            money_rows = list(mc_show.index[:6])

            def mc_cell(v, row, col):
                if row in money_rows:
                    return f"${v:,.0f}", ""
                if row.startswith("Chance"):
                    return fmt(v, "{:.1%}"), ""
                return fmt(v, "{:.1%}" if row == "Median largest fall" else "{:.2%}"), ""

            st.markdown(ui.table(mc_show, mc_cell, key="montecarlo", first_header="", highlight=(lead,),
                                 row_class=lambda r: "sum" if r.startswith("Chance of reaching") or r == "Median largest fall"
                                 else ""), unsafe_allow_html=True)
            se = 0.5 / np.sqrt(n_paths)
            st.markdown(ui.note(
                f"Losing money: ending below the ${invested_end:,.0f} invested. Largest fall: the deepest drop from a "
                f"previous high along the path. With {n_paths:,} paths a probability is accurate to about "
                f"±{se:.1%} (Monte Carlo error shrinks like 1/√paths, Lecture 5)."), unsafe_allow_html=True)

        n_hist = len(history)
        st.markdown(ui.note(
            f"<b>How it works.</b> The simulation draws future monthly net returns from the {n_hist} months of the "
            f"evaluation window ({period}, net of {cost_bps} bps, the settings on the left). "
            + {"bootstrap": "Each simulated month is one past month picked at random, the same month for every "
                            "portfolio, so fat tails and the link between the portfolios are kept and no distribution "
                            "is assumed. ",
               "block": "Each simulated year is a run of 12 consecutive past months picked at random, the same run for "
                        "every portfolio; this also keeps streaks such as crises and trends together. ",
               "normal": "Monthly returns are drawn from a multivariate normal distribution with the past monthly means, "
                         "volatilities and correlations (as in Lecture 5, with monthly figures so no √12 scaling is "
                         "needed). The normal distribution has thinner tails than the real returns (see the Risk tab). "}[mc_model]
            + "Wealth grows as in Lecture 5's saving plan: (wealth + contribution) × (1 + return) each month. The seed is "
              f"fixed ({extras.MC_SEED}), so the same settings always give the same numbers. <b>This is not a forecast:</b> "
              "it assumes the future looks like the sampled past, with no change in markets, costs or the strategy."),
            unsafe_allow_html=True)



@st.cache_data
def quantstats_check(nets, bench, rf):
    """Notebook section 7.3: quantstats gives the same CAGR, volatility, Sharpe, max drawdown, alpha and beta."""
    import quantstats

    rf_w = rf.loc[bench.index]
    for name, r in nets.items():
        ours = core.performance(r, rf, bench)
        excess_greeks = quantstats.stats.greeks(r - rf_w, bench - rf_w, periods=12)
        theirs = {
            "CAGR": quantstats.stats.cagr(r, periods=12),
            "Volatility": quantstats.stats.volatility(r, periods=12),
            "Sharpe": quantstats.stats.sharpe(r - rf_w, periods=12),
            "Max drawdown": quantstats.stats.max_drawdown(r),
            "Alpha": excess_greeks["alpha"],
            "Beta": excess_greeks["beta"],
        }
        for metric, value in theirs.items():
            if not np.isclose(ours[metric], value, rtol=0, atol=1e-10):
                return False
    return True


@st.cache_data
def quarterly_ok(prices, returns, rf):
    """extras.rebalanced_weights(every=3) is the notebook's quarterly_weights, value for value."""
    w = core.make_weights(prices, core.LOOKBACKS)
    return bool(extras.rebalanced_weights(w, returns, rf, 3).equals(extras.quarterly_weights(w, returns, rf))
                and extras.rebalanced_weights(w, returns, rf, 1).equals(w))


@st.cache_data
def mc_ok():
    return extras.monte_carlo_self_test()


@st.cache_data
def quantstats_tail_check(nets):
    """The normal VaR, skewness and excess kurtosis of the Risk tab equal quantstats' own functions."""
    import quantstats

    for r in nets.values():
        ours = extras.tail_risk(r)
        theirs = {"VaR 95%, normal": quantstats.stats.value_at_risk(r, confidence=0.95),
                  "VaR 99%, normal": quantstats.stats.value_at_risk(r, confidence=0.99),
                  "Skewness": quantstats.stats.skew(r), "Excess kurtosis": quantstats.stats.kurtosis(r)}
        if not all(np.isclose(ours[k], v, rtol=0, atol=1e-10) for k, v in theirs.items()):
            return False
    return True


# ---------------------------------------------------------------------------
# Methodology
# ---------------------------------------------------------------------------
with tab_about:
    left, right = st.columns([3, 2], gap="large")
    group = f" · Group: {GROUP_NAME}" if GROUP_NAME else ""
    with left, card():
        st.markdown(
            "<div class='fs-text'>"
            "<h4>Data</h4><p>Monthly prices of SPY, EFA, EEM, IEF and GLD from Yahoo Finance (via <code>yfinance</code>), "
            "adjusted for dividends and splits, and the 3-month US T-bill rate (TB3MS) from FRED, converted to a monthly "
            "return with rf = (1 + TB3MS/100)^(1/12) − 1. Sample Dec 2004 to Dec 2025; 2005 is used only to start the "
            f"12-month signal, so results run from Jan 2006. Data source for this session: <b>{source}</b>.</p>"
            "<p><i>Data note:</i> in the downloaded monthly data, SPY has a return of exactly 0% in November 2010 "
            "(identical adjusted closes for October and November). This is most likely a yfinance monthly-data artifact; "
            "the actual return was about −0.2%. The effect on the results is negligible, so, as in the notebook, the data "
            "are kept as downloaded.</p>"
            "<h4>Rule</h4><p>At the close of each month every ETF gets a trend score: the share of the chosen look-back "
            "horizons over which its return was positive. During the next month it holds that share of its base weight; "
            "the rest is held in T-bills. The score uses prices up to the close of the previous month only (no "
            "look-ahead), and the trade is assumed to happen at that same closing price, which is slightly optimistic. "
            "No short selling, no leverage.</p>"
            "<h4>Costs</h4><p>Trading costs are charged on turnover (the sum of absolute weight changes after prices "
            "drift), at the rate set on the left, for both the strategy and the static 80/20. Moving into or out of "
            "T-bills is free.</p>"
            "<h4>Same numbers as the notebook</h4><p>Every calculation comes from <code>core.py</code>, which copies the "
            f"functions of our submitted notebook, <code>{NOTEBOOK}</code> (<code>make_score</code>, "
            "<code>make_weights</code>, <code>backtest</code>, <code>sharpe</code>, <code>max_drawdown</code>, "
            "<code>performance</code> and the code behind its tables). With the notebook's settings (all four horizons, "
            "10 bps, window from Jan 2006, alpha and beta against the static 80/20) the Performance tab reproduces the "
            "notebook's main table (section 7.1) and the Costs and crises tab its sections 6.1 to 6.4. This version only "
            "changes the layout: <code>core.py</code> and the data are the same files as in the original app. The "
            "calendar-year returns and the drawdown dates are extra views of the same monthly net returns.</p>"
            "<h4>Extra analyses (app only)</h4><p>These are not in the notebook's tables. They are computed in "
            "<code>extras.py</code>, only from the notebook's functions in <code>core.py</code> and the monthly net "
            "returns they give, so they add no new rule and change no number of the notebook.</p>"
            "<p><b>Monthly returns</b> (Performance tab): each month's net return by year, with the compounded year. "
            "<b>Tail risk, worst months, drawdowns and recovery</b> (Risk tab): historical and normal value at risk and "
            "expected shortfall (CVaR) at 95% and 99%, skewness and kurtosis, the ten worst months, and every fall below "
            "an earlier high with the months it took to recover.</p>"
            "<p><b>Strategy lab:</b> the same rule (lagged trend score × base weight, the rest in T-bills) with your own "
            "horizons, base weights, cost and rebalancing frequency, run through the notebook's <code>make_score</code> "
            "and <code>backtest</code>. Less frequent rebalancing uses the notebook's quarterly method (section 8): "
            "trades only in the chosen months, holdings drift in between. At the notebook's settings the lab gives "
            "exactly the notebook strategy, and its quarterly and horizon rows are the notebook's section 8.1.</p>"
            "<p><b>Monte Carlo</b> (Lecture 5): 10,000 simulated futures of the monthly net returns of each portfolio, "
            "drawn from the evaluation window by bootstrap (single months or 12-month blocks) or from a multivariate "
            "normal distribution, with the same draws for every portfolio and a fixed seed. It shows the range of "
            "outcomes, not a forecast: it assumes the future resembles the sampled past.</p>"
            f"<h4>Links</h4><p><a href='{APP_URL}'>This app</a> · <a href='{REPO_URL}'>source code on GitHub</a> · "
            f"<a href='{ORIGINAL_APP_URL}'>original version of the app</a>{group}</p>"
            "</div>",
            unsafe_allow_html=True,
        )
    model_checks = {
        "Backtest engine passes the notebook's hand-calculated examples (section 2.1)": engine_ok(),
        "Weights plus T-bills add up to 100% every month": bool(np.allclose(w_strat.sum(axis=1) + bt_strat["cash_w"], 1)),
        "No ETF ever holds more than its base weight": bool((w_strat <= core.BASE_WEIGHTS + 1e-12).all().all()),
        "A trend score of 1 everywhere gives exactly the static 80/20 (section 5.1)": bool(
            core.backtest(core.make_weights(pd.DataFrame({t: np.arange(1.0, len(prices) + 1) for t in core.TICKERS},
                                                         index=prices.index), core.LOOKBACKS),
                          returns, rf, cost=cost).equals(bt_static)),
    }
    try:
        model_checks["quantstats gives the same CAGR, volatility, Sharpe, max drawdown, alpha and beta (section 7.3)"] = (
            quantstats_check(series, series[bench_label], rf))
    except Exception as err:  # the app still works without the cross-check
        model_checks[f"quantstats cross-check could not run ({type(err).__name__})"] = None
    # Checks of the extra analyses
    model_checks["Strategy lab at the notebook's settings gives exactly the notebook strategy and the static 80/20"] = bool(
        lab_run(core.LOOKBACKS, BASE_ITEMS, 1, cost).equals(
            core.backtest(core.make_weights(prices, core.LOOKBACKS), returns, rf, cost=cost))
        and lab_run([], BASE_ITEMS, 1, cost).equals(bt_static))
    model_checks["Lab's quarterly rebalancing gives exactly the notebook's quarterly weights (section 8)"] = (
        quarterly_ok(prices, returns, rf))
    model_checks["Monte Carlo with a constant return gives Lecture 5's deterministic saving-plan value"] = mc_ok()
    try:
        model_checks["quantstats gives the same normal VaR 95% and 99%, skewness and kurtosis (Risk tab)"] = (
            quantstats_tail_check(series))
    except Exception as err:
        model_checks[f"quantstats tail-risk cross-check could not run ({type(err).__name__})"] = None
    with right, card():
        st.markdown(ui.section("Model validation", "Run on every change"), unsafe_allow_html=True)
        st.markdown(ui.checks(model_checks), unsafe_allow_html=True)

st.markdown(
    "<div class='fs-foot'>Hypothetical, backtested results: the portfolios were not traded. Returns are net of the "
    "transaction costs stated above; no management fees or taxes are modelled. Past performance does not predict "
    "future returns. For education only (Nova SBE, 2270 Financial Modeling); this is not investment advice.</div>",
    unsafe_allow_html=True,
)
