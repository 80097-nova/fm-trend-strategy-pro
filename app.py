"""Streamlit app for the 2270 Financial Modeling group assignment: professional (fact-sheet) version.

Same calculations as the original app: every number comes from core.py, an exact copy of the original
app's core.py, which mirrors the group's submitted notebook (FM_Group_Project_Final.ipynb).
This file reads the user's choices, calls those functions and lays out the results; ui.py only
formats and draws them.
Run locally with:  streamlit run app.py
"""

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

import core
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
for k, v in DEFAULTS.items():
    st.session_state.setdefault(k, v)


def reset_defaults():
    for k, v in DEFAULTS.items():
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


def vs(metric, pattern, better="higher", unit="pp"):
    """Sub-lines of a key figure: the comparison portfolio's value, then the difference."""
    diff = m[metric] - ref[metric]
    diff_text = f"{diff * 100:+.2f} pp" if unit == "pp" else (f"{diff * 100:+.1f} pp" if unit == "pp1" else f"{diff:+.2f}")
    return (f"{comp_short} {fmt(ref[metric], pattern)}<br>"
            f"<b class='{ui.sign_class(diff, better)}'>{diff_text.replace('-', '−')}</b> vs {comp_short}")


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


tab_perf, tab_risk, tab_costs, tab_pos, tab_about = st.tabs(
    ["Performance", "Risk", "Costs and crises", "Positioning", "Methodology"]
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
    with right, card():
        st.markdown(ui.section("Model validation", "Run on every change"), unsafe_allow_html=True)
        st.markdown(ui.checks(model_checks), unsafe_allow_html=True)

st.markdown(
    "<div class='fs-foot'>Hypothetical, backtested results: the portfolios were not traded. Returns are net of the "
    "transaction costs stated above; no management fees or taxes are modelled. Past performance does not predict "
    "future returns. For education only (Nova SBE, 2270 Financial Modeling); this is not investment advice.</div>",
    unsafe_allow_html=True,
)
