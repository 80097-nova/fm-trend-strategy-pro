"""The app's extra analyses: Strategy lab, tail risk, monthly returns and the Monte Carlo projection.

core.py holds the notebook's calculations and is not changed. This file only builds on them:

  NOTEBOOK  copied word for word from FM_Group_Project_Final.ipynb (section 8, quarterly rebalancing).
  APP ONLY  new views for the app. They use the notebook's functions in core.py (make_score, backtest,
            growth_of_one) and the monthly net returns those give. None of them changes the strategy's
            rule or the notebook's numbers.
"""

from itertools import combinations
from statistics import NormalDist

import numpy as np
import pandas as pd

import core

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


# ---------------------------------------------------------------------------
# NOTEBOOK, section 8: quarterly rebalancing
# ---------------------------------------------------------------------------
def quarterly_weights(monthly_weights, returns, rf):
    """Rows for Jan/Apr/Jul/Oct = monthly strategy; other rows = previous holdings after price drift."""
    w = monthly_weights.copy()
    for prev, month in zip(w.index[:-1], w.index[1:]):
        if month.month not in (1, 4, 7, 10):
            r_assets = returns.loc[prev, w.columns]
            r_p = (w.loc[prev] * r_assets).sum() + (1 - w.loc[prev].sum()) * rf.loc[prev]
            w.loc[month] = w.loc[prev] * (1 + r_assets) / (1 + r_p)
    return w


# ---------------------------------------------------------------------------
# APP ONLY: Strategy lab
# ---------------------------------------------------------------------------
REBALANCING = {"Monthly": 1, "Quarterly": 3, "Every 6 months": 6, "Yearly": 12}


def rebalanced_weights(monthly_weights, returns, rf, every):
    """The notebook's quarterly_weights for any frequency: trade every `every` months, starting in January;
    in between, no trades and no signal updates, and the holdings (cash too) drift with prices.

    Same formulas as quarterly_weights (on numpy rows, for speed); only the list of trading months changes.
    every=1 returns the monthly weights unchanged; every=3 gives exactly quarterly_weights (the app checks
    this on every run, see the Methodology tab)."""
    trade_months = [m for m in range(1, 13) if (m - 1) % every == 0]
    w = monthly_weights.to_numpy(dtype=float, copy=True)       # numpy rows: same sums, about 50x faster
    r = returns.loc[monthly_weights.index, monthly_weights.columns].to_numpy()
    f = rf.loc[monthly_weights.index].to_numpy()
    for i, month in enumerate(monthly_weights.index):
        if i > 0 and month.month not in trade_months:
            prev = w[i - 1]
            r_p = (prev * r[i - 1]).sum() + (1 - prev.sum()) * f[i - 1]
            w[i] = prev * (1 + r[i - 1]) / (1 + r_p)
    return pd.DataFrame(w, index=monthly_weights.index, columns=monthly_weights.columns)


def lab_weights(prices, lookbacks, base_weights, bt_index):
    """The notebook's make_weights (lagged trend score x base weight) with the lab's own base weights.

    With no horizons there is no trend filter: the base weights every month (like the static 80/20).
    With the notebook's base weights this is exactly core.make_weights / core.static_weights."""
    base_weights = base_weights[core.TICKERS]
    if not lookbacks:
        return pd.DataFrame([base_weights] * len(bt_index), index=bt_index)
    return core.make_score(prices, sorted(lookbacks)) * base_weights


def lab_backtest(prices, returns, rf, lookbacks, base_weights, every, cost):
    """Weights of the lab variant -> rebalancing frequency -> the notebook's backtest engine."""
    bt_index = returns.loc[core.BT_START:core.BT_END].index
    w = lab_weights(prices, lookbacks, base_weights, bt_index)
    if every > 1:
        w = rebalanced_weights(w, returns, rf, every)
    return core.backtest(w, returns, rf, cost=cost)


def horizon_sets():
    """All 15 non-empty combinations of the 1, 3, 6 and 12-month horizons."""
    return [list(c) for n in range(1, 5) for c in combinations(core.LOOKBACKS, n)]


# ---------------------------------------------------------------------------
# APP ONLY: tail risk of the monthly returns
# ---------------------------------------------------------------------------
def tail_risk(r):
    """Value at risk and expected shortfall (CVaR) of monthly simple returns r.

    Historical VaR q%: the q% quantile of the monthly returns (pandas, linear interpolation): in q% of
    the months the return was at or below it. CVaR q%: the average return of those months (r <= VaR).
    Normal VaR: mean + z x standard deviation, as if returns were normal (same as quantstats'
    value_at_risk). Skewness and excess kurtosis: pandas' sample versions (as quantstats).
    """
    out = {}
    for q in (0.05, 0.01):
        var = r.quantile(q)
        out[f"VaR {1 - q:.0%}, historical"] = var
        out[f"CVaR {1 - q:.0%}, historical"] = r[r <= var].mean()
    for q in (0.05, 0.01):
        out[f"VaR {1 - q:.0%}, normal"] = r.mean() + NormalDist().inv_cdf(q) * r.std()
    out["Worst month"] = r.min()
    out["Best month"] = r.max()
    out["Months with a gain"] = (r > 0).mean()
    out["Skewness"] = r.skew()
    out["Excess kurtosis"] = r.kurt()
    return out


def drawdown_episodes(r):
    """Every fall below a previous high of the value path of r (value 1 the month before r starts).

    An episode starts at a high (peak), reaches its lowest value (low) and ends in the first month the
    value is back at least at the peak (recovered); an episode still open at the end is 'not yet'
    recovered. Months are counted as in the Risk tab's 'Largest drawdown' table."""
    value = core.growth_of_one(r)
    dates, v = value.index, value.to_numpy()
    rows, peak, low = [], 0, None
    for i in range(1, len(v)):
        if v[i] >= v[peak]:
            if low is not None:
                rows.append((peak, low, i))
                low = None
            peak = i
        elif low is None or v[i] < v[low]:
            low = i
    if low is not None:
        rows.append((peak, low, None))
    table = pd.DataFrame([{
        "Depth": v[lo] / v[pk] - 1,
        "Peak": dates[pk], "Low": dates[lo], "Recovered": dates[rec] if rec is not None else None,
        "Months to the low": lo - pk,
        "Months to recover": (rec - lo) if rec is not None else None,
        "Months below the peak": (rec - pk) if rec is not None else None,
        "Open months": len(v) - 1 - pk,
    } for pk, lo, rec in rows])
    if table.empty:
        return table
    return table.sort_values("Depth").reset_index(drop=True)


# ---------------------------------------------------------------------------
# APP ONLY: monthly returns grid (years x months)
# ---------------------------------------------------------------------------
def monthly_grid(r):
    """Monthly returns by year (rows) and month (columns), plus the year's compounded return."""
    grid = pd.DataFrame({"year": r.index.year, "month": r.index.month, "r": r.to_numpy()}).pivot(
        index="year", columns="month", values="r")
    grid = grid.reindex(columns=range(1, 13))
    grid.columns = MONTHS
    grid["Year"] = (1 + r).groupby(r.index.year).prod() - 1
    grid.index.name = "Year"
    return grid


# ---------------------------------------------------------------------------
# APP ONLY: Monte Carlo projection (method of Lecture 5)
# ---------------------------------------------------------------------------
MC_MODELS = {
    "Historical months (bootstrap)": "bootstrap",
    "Historical 12-month blocks": "block",
    "Normal distribution (Lecture 5)": "normal",
}
MC_SEED = 2270


def simulate_returns(history, months, model, n_paths, seed=MC_SEED, block=12):
    """Simulated monthly returns, shape (paths, months, portfolios), from the history's monthly returns.

    Every path uses the same draw for all portfolios (the same historical months, or the same normal
    shock), so the portfolios are compared in the same simulated worlds.
      bootstrap : each month is a randomly chosen historical month (with replacement)
      block     : runs of 12 consecutive historical months, chosen at random (keeps crises and trends
                  together)
      normal    : multivariate normal with the history's monthly means, volatilities and correlations
                  (monthly figures: no annual-to-monthly scaling, so no sqrt(12) pitfall)
    """
    rng = np.random.default_rng(seed)
    h = np.asarray(history, dtype=float)
    n_hist = h.shape[0]
    if model == "bootstrap":
        return h[rng.integers(0, n_hist, size=(n_paths, months))]
    if model == "block":
        n_blocks = -(-months // block)
        starts = rng.integers(0, n_hist - block + 1, size=(n_paths, n_blocks))
        idx = (starts[:, :, None] + np.arange(block)).reshape(n_paths, -1)[:, :months]
        return h[idx]
    if model == "normal":
        return rng.multivariate_normal(h.mean(axis=0), np.cov(h, rowvar=False), size=(n_paths, months))
    raise ValueError(f"unknown model {model}")


def project(sim, start_value, monthly_add, target, loss):
    """Wealth paths of one portfolio and the statistics shown in the app.

    sim : simulated monthly returns (paths x months).
    Wealth follows Lecture 5's saving plan: wealth = (wealth + contribution) x (1 + r) each month,
    starting from start_value. Money invested = start_value + contributions so far.
    The fall along the way is the drawdown of the portfolio's value of 1 (it ignores contributions)."""
    months = sim.shape[1]
    growth = np.cumprod(1 + sim, axis=1)                                   # value of 1, months 1..T
    prev = np.concatenate([np.ones((sim.shape[0], 1)), growth[:, :-1]], axis=1)
    wealth = growth * (start_value + monthly_add * np.cumsum(1 / prev, axis=1))
    invested = start_value + monthly_add * np.arange(1, months + 1)
    peak = np.maximum.accumulate(np.concatenate([np.ones((sim.shape[0], 1)), growth], axis=1), axis=1)[:, 1:]
    max_dd = (growth / peak - 1).min(axis=1)
    final = wealth[:, -1]
    bands = np.percentile(wealth, [5, 25, 50, 75, 95], axis=0)
    bands = np.concatenate([np.full((5, 1), float(start_value)), bands], axis=1)   # month 0 = today
    pct = np.percentile(final, [5, 25, 50, 75, 95])
    years = months / 12
    return {
        "bands": bands,                     # 5 x (T + 1): 5th, 25th, 50th, 75th, 95th percentile by month
        "invested": np.concatenate([[float(start_value)], invested]),
        "final": final,
        "stats": {
            "Median value": pct[2],
            "Average value": final.mean(),
            "5th percentile (bad case)": pct[0],
            "25th percentile": pct[1],
            "75th percentile": pct[3],
            "95th percentile (good case)": pct[4],
            "Chance of reaching the target": (final >= target).mean(),
            "Chance of losing money": (final < invested[-1]).mean(),
            "Chance of ending more than X down": (final < (1 - loss) * invested[-1]).mean(),
            "Chance of a fall of X along the way": (max_dd <= -loss).mean(),
            "Median largest fall": np.median(max_dd),
            "Median return per year": np.median(growth[:, -1]) ** (1 / years) - 1,
        },
    }


def monte_carlo(history, years, start_value, monthly_add, target, loss, model, n_paths, seed=MC_SEED):
    """Projection of every portfolio in `history` (DataFrame of monthly net returns) for `years` years."""
    sims = simulate_returns(history.to_numpy(), int(years * 12), model, n_paths, seed)
    return {name: project(sims[:, :, j], start_value, monthly_add, target, loss)
            for j, name in enumerate(history.columns)}


def monte_carlo_self_test():
    """Lecture 5's deterministic benchmark: with the same return every month, every simulated path must give
    the deterministic saving-plan value, and nothing can fall. Raises if the simulation is wrong."""
    idx = pd.date_range("2000-01-01", periods=24, freq="MS")
    hist = pd.DataFrame({"A": 0.01, "B": -0.005}, index=idx)
    for model in ("bootstrap", "block"):
        res = monte_carlo(hist, 5, 1_000, 50, 2_000, 0.2, model, 200)
        w = 1_000.0
        for _ in range(60):
            w = (w + 50) * 1.01                     # Lecture 5: wealth = (wealth + contribution) * (1 + r)
        assert np.allclose(res["A"]["final"], w, rtol=1e-12)
        assert res["A"]["stats"]["Chance of a fall of X along the way"] == 0
        assert np.isclose(res["A"]["stats"]["Median return per year"], 1.01 ** 12 - 1)
        assert res["B"]["stats"]["Chance of losing money"] == 1
    # the normal model draws with the history's mean and covariance
    rng_hist = pd.DataFrame(np.random.default_rng(0).normal(0.01, 0.04, size=(240, 2)), columns=["A", "B"])
    sim = simulate_returns(rng_hist.to_numpy(), 120, "normal", 4_000)
    assert np.allclose(sim.reshape(-1, 2).mean(axis=0), rng_hist.mean(), atol=5e-4)
    assert np.allclose(sim.reshape(-1, 2).std(axis=0), rng_hist.std(), rtol=0.01)
    return True
