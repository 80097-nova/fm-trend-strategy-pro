# Trend-filtered 80/20 portfolio: interactive backtest (professional version)

- **This app:** https://fm-trend-strategy-pro.streamlit.app/
- **This code:** https://github.com/80097-nova/fm-trend-strategy-pro
- **Original app:** https://fm-trend-strategy.streamlit.app/ ([code](https://github.com/80097-nova/fm-trend-strategy))
- **Course:** 2270 Financial Modeling (Nova SBE), group assignment.

The same app as the original, laid out like a modern investment dashboard in dark-blue tones: a
report header, key figures, dense performance tables and clean charts on rounded panels. Same data, same rules and same calculations as the original app and the notebook
submitted with our prospectus, `FM_Group_Project_Final.ipynb`.

## The strategy in one paragraph

A global portfolio of five ETFs with base weights SPY 50%, EFA 20%, EEM 10%, IEF 10% and GLD 10%
(80% equities, 20% bonds and gold), rebalanced monthly. Each month every ETF gets a trend score
from its past returns over several horizons; it keeps that share of its base weight and the rest
is held in 3-month US T-bills. Benchmarks: the same five ETFs at fixed weights (static 80/20) and SPY.

## What you can change

| Control | Effect |
| --- | --- |
| Trend filter | The full strategy (several horizons), a 12-month filter only, or no filter (static 80/20) |
| Horizons in the trend score | Any mix of 1, 3, 6 and 12 months |
| Transaction cost | 0 to 100 bps per 100% turnover, paid by the strategy and the static 80/20 |
| Start of the evaluation window | Any month from Jan 2006 that leaves at least 3 years of results |
| Benchmark for alpha, beta and IR | The static 80/20 (as in the notebook) or SPY |
| Reset to the notebook's settings | Puts every control back to the notebook's choices |

A badge in the header says whether the page shows the notebook's settings or a custom scenario.

## What the page shows

| Tab | Content |
| --- | --- |
| Key figures (top) | Return, volatility, Sharpe ratio, max drawdown, alpha and turnover of the strategy, net of costs, against the static 80/20 |
| Performance | Growth of 1 (linear or log scale), the performance table gross and net of costs (notebook 7.1), calendar-year returns, CSV downloads |
| Risk | Drawdowns over time; depth, peak, low and recovery month of each portfolio's largest drawdown |
| Costs and crises | Turnover, cost sensitivity, breakeven costs and the crisis years 2008, 2020 and 2022 (notebook 6.1 to 6.4) |
| Positioning | What the strategy holds in each ETF and in T-bills month by month (notebook 4.1) and in the last month |
| Methodology | Data, rule, costs, links, and the checks the app runs on every change |

## Same numbers as the notebook and the original app

`core.py` and the files in `data/` are exact copies of the original app's files. `core.py` holds the
functions of `FM_Group_Project_Final.ipynb` (data download and checks, `backtest`, `make_score`,
`make_weights`, `sharpe`, `max_drawdown`, `performance`, and the code behind the tables of sections
6.1 to 6.4 and 7.1). `app.py` reads the user's choices and calls those functions with the same lines
as the original app; `ui.py` only formats and draws the results (colours, tables, charts).

With the notebook's settings (all four horizons, 10 bps, window from Jan 2006, alpha and beta
against the static 80/20) the app shows the same numbers as the notebook's main table (section 7.1)
and its sections 6.1 to 6.4. We checked this value by value against the notebook, and checked that
the app shows the same tables as the original app for ten other settings. The calendar-year returns
and the drawdown dates are extra views of the same monthly net returns (no new assumptions).

## Data

- Monthly prices of SPY, EFA, EEM, IEF and GLD from Yahoo Finance through `yfinance`, adjusted for
  dividends and splits. Dec 2004 to Dec 2025; 2005 only starts the 12-month signal.
- The 3-month T-bill rate (TB3MS) from FRED's public CSV, converted to a monthly return with
  `rf = (1 + TB3MS/100)**(1/12) - 1`.
- Data note: in the downloaded monthly data, SPY has a return of exactly 0% in November 2010
  (identical adjusted closes for October and November). This is most likely a yfinance monthly-data
  artifact; the actual return was about −0.2%. The effect on the results is negligible, so, as in the
  notebook, the data are kept as downloaded.
- The download is cached for a day. If Yahoo Finance or FRED cannot be reached (Yahoo sometimes
  blocks cloud servers), the app uses `data/prices.csv` and `data/rf.csv`, which are exports of the
  same data from the notebook, and says so on the page.

## Run it on your own computer

```bash
pip install -r requirements.txt
streamlit run app.py
```

Same packages and versions as the original app (`requirements.txt` is the same file). The live app
runs on Streamlit Community Cloud with Python 3.14.

## Files

| File | What it is |
| --- | --- |
| `app.py` | The page: controls, calculations through `core.py`, layout |
| `ui.py` | Look of the page: colours, tables, charts (no calculations) |
| `core.py` | The notebook's calculations (same file as the original app) |
| `.streamlit/config.toml` | Dark-blue theme and fonts (no numbers) |
| `data/` | Backup copy of the notebook's data, used only if the live download fails |
| `requirements.txt` | Packages and versions |

## Use of AI

Built with AI coding assistance (Claude). We checked the output by comparing every number the app
shows with the notebook and with the original app, and by running the notebook's own engine tests
inside the app (see "Methodology" in the app).

For education only. Hypothetical, backtested results; past performance does not predict future
returns. This is not investment advice.
