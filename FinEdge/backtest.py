"""
backtest.py
-----------
FinEdge – Risk-Based Investment Recommendation Engine

Backtesting engine:
  - Splits dataset: Train 2000-2018 | Test 2019-2021
  - Applies optimised weights to out-of-sample test period
  - Calculates CAGR, Volatility, Sharpe, Max Drawdown
  - Compares against equal-weight benchmark
  - Produces a cumulative return comparison chart
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from metrics import RISK_FREE_RATE, TRADING_DAYS


# ─────────────────────────────────────────────────────────────────────────────
# Train / Test Split
# ─────────────────────────────────────────────────────────────────────────────

def train_test_split_returns(returns_df: pd.DataFrame,
                             train_end: str = "2018-12-31",
                             test_start: str = "2019-01-01"
                             ) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Split the returns DataFrame into train and test periods.

    Train : 2000 – 2018  (model fitting / portfolio optimisation)
    Test  : 2019 – 2021  (out-of-sample backtest)
    """
    train = returns_df.loc[:train_end].copy()
    test  = returns_df.loc[test_start:].copy()

    print(f"[INFO] Train period: {train.index.min().date()} → {train.index.max().date()}  "
          f"({len(train)} days)")
    print(f"[INFO] Test  period: {test.index.min().date()} → {test.index.max().date()}  "
          f"({len(test)} days)")
    return train, test


# ─────────────────────────────────────────────────────────────────────────────
# Portfolio NAV Series
# ─────────────────────────────────────────────────────────────────────────────

def portfolio_nav(weights_dict: dict,
                  test_returns: pd.DataFrame,
                  initial_value: float = 1.0) -> pd.Series:
    """
    Compute the daily NAV (Net Asset Value) of a portfolio on the test set.

    NAV_t = NAV_{t-1} × exp(r_portfolio_t)

    where r_portfolio_t = Σ w_i × r_i_t  (weighted sum of log-returns).

    Parameters
    ----------
    weights_dict  : {symbol: weight} dict (weights need not sum exactly to 1;
                    they are re-normalised for numerical safety).
    test_returns  : Wide log-return DataFrame for the test period.
    initial_value : Starting portfolio value (1.0 = indexed).

    Returns
    -------
    nav : pd.Series indexed by Date
    """
    # Align weights to available columns in test set
    symbols  = [s for s in weights_dict if s in test_returns.columns]
    weights  = np.array([weights_dict[s] for s in symbols])
    weights /= weights.sum()                        # re-normalise

    port_log_returns = test_returns[symbols].dot(weights)   # daily portfolio log-return
    nav              = initial_value * np.exp(port_log_returns.cumsum())
    nav.name         = "Portfolio_NAV"
    return nav


def equal_weight_nav(test_returns: pd.DataFrame,
                     initial_value: float = 1.0) -> pd.Series:
    """Equal-weight benchmark: 1/N allocation across all test-set stocks."""
    n       = test_returns.shape[1]
    weights = np.full(n, 1.0 / n)
    port_lr = test_returns.dot(weights)
    nav     = initial_value * np.exp(port_lr.cumsum())
    nav.name = "EqualWeight_NAV"
    return nav


# ─────────────────────────────────────────────────────────────────────────────
# Backtest Metrics
# ─────────────────────────────────────────────────────────────────────────────

def cagr(nav: pd.Series) -> float:
    """
    Compound Annual Growth Rate.

    CAGR = (Final NAV / Initial NAV) ^ (252 / n_days) − 1

    Uses actual trading days (not calendar days) for precision.
    """
    n_days    = len(nav)
    total_ret = nav.iloc[-1] / nav.iloc[0]
    years     = n_days / TRADING_DAYS
    return float(total_ret ** (1.0 / years) - 1)


def max_drawdown(nav: pd.Series) -> float:
    """
    Maximum Drawdown: the largest peak-to-trough decline in NAV.

    MDD = max( (Peak − Trough) / Peak )

    A critical risk metric: measures the worst-case loss an investor
    could have experienced if they bought at a peak and sold at the trough.
    """
    rolling_peak  = nav.cummax()
    drawdown      = (nav - rolling_peak) / rolling_peak
    return float(drawdown.min())          # negative value; smallest = worst


def backtest_metrics(nav: pd.Series,
                     rfr: float = RISK_FREE_RATE) -> dict:
    """Aggregate all backtest performance metrics for a NAV series."""
    # Daily log-returns from the NAV
    daily_lr  = np.log(nav / nav.shift(1)).dropna()

    ann_vol   = float(daily_lr.std(ddof=1) * np.sqrt(TRADING_DAYS))
    ann_cagr  = cagr(nav)
    sr        = (ann_cagr - rfr) / ann_vol if ann_vol > 1e-9 else np.nan
    mdd       = max_drawdown(nav)

    return {
        "CAGR":                ann_cagr,
        "Annualised_Volatility": ann_vol,
        "Sharpe_Ratio":        sr,
        "Max_Drawdown":        mdd,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Run Full Backtest
# ─────────────────────────────────────────────────────────────────────────────

def run_backtest(optimised_weights: dict,
                 test_returns: pd.DataFrame,
                 label: str = "Optimised Portfolio",
                 rfr: float = RISK_FREE_RATE) -> dict:
    """
    Run a backtest for both the optimised portfolio and an equal-weight
    benchmark and return their metrics along with NAV series.

    Parameters
    ----------
    optimised_weights : {symbol: weight} from the recommender / optimizer.
    test_returns      : Out-of-sample daily log-return DataFrame.
    label             : Display name for the optimised portfolio.
    rfr               : Risk-free rate for Sharpe calculation.

    Returns
    -------
    results : dict with sub-dicts for 'optimised' and 'equal_weight', plus NAV series.
    """
    nav_opt  = portfolio_nav(optimised_weights, test_returns)
    nav_eq   = equal_weight_nav(test_returns)

    metrics_opt = backtest_metrics(nav_opt, rfr)
    metrics_eq  = backtest_metrics(nav_eq,  rfr)

    return {
        "label":          label,
        "optimised":      metrics_opt,
        "equal_weight":   metrics_eq,
        "nav_optimised":  nav_opt,
        "nav_equal":      nav_eq,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Print Backtest Results
# ─────────────────────────────────────────────────────────────────────────────

def print_backtest_results(results: dict) -> None:
    """Display a side-by-side comparison table."""
    sep = "─" * 60
    print(f"\n{sep}")
    print(f"  Backtest Results  –  {results['label']}")
    print(sep)
    print(f"  {'Metric':<28} {'Optimised':>12} {'Equal-Wt':>12}")
    print(sep)
    metrics_map = [
        ("CAGR",                   "CAGR",                 ".2%"),
        ("Annualised_Volatility",   "Ann. Volatility",      ".2%"),
        ("Sharpe_Ratio",            "Sharpe Ratio",         ".3f"),
        ("Max_Drawdown",            "Max Drawdown",         ".2%"),
    ]
    for key, display, fmt in metrics_map:
        opt_val = results["optimised"][key]
        eq_val  = results["equal_weight"][key]
        print(f"  {display:<28} {opt_val:>12{fmt}} {eq_val:>12{fmt}}")
    print(sep + "\n")


# ─────────────────────────────────────────────────────────────────────────────
# Cumulative Return Plot
# ─────────────────────────────────────────────────────────────────────────────

def plot_cumulative_returns(results: dict,
                            save_path: str = "cumulative_returns.png") -> None:
    """
    Line chart comparing cumulative NAV of:
      - Optimised portfolio
      - Equal-weight benchmark

    A rising curve above the benchmark confirms alpha generation.
    Drawdown periods are highlighted in the bottom subplot.
    """
    nav_opt = results["nav_optimised"]
    nav_eq  = results["nav_equal"]

    # ── Drawdown series ───────────────────────────────────────────────────────
    dd_opt = (nav_opt - nav_opt.cummax()) / nav_opt.cummax() * 100
    dd_eq  = (nav_eq  - nav_eq.cummax())  / nav_eq.cummax()  * 100

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(13, 8),
                                    gridspec_kw={"height_ratios": [3, 1]},
                                    sharex=True)

    # ── Upper: NAV curves ─────────────────────────────────────────────────────
    ax1.plot(nav_opt.index, nav_opt.values, color="#1a7abd", linewidth=2.0,
             label=f"Optimised  (CAGR {results['optimised']['CAGR']:.2%}  "
                   f"SR {results['optimised']['Sharpe_Ratio']:.2f})")
    ax1.plot(nav_eq.index, nav_eq.values, color="#e07b00", linewidth=1.6,
             linestyle="--",
             label=f"Equal-Weight  (CAGR {results['equal_weight']['CAGR']:.2%}  "
                   f"SR {results['equal_weight']['Sharpe_Ratio']:.2f})")

    ax1.axhline(1.0, color="grey", linewidth=0.8, linestyle=":")
    ax1.set_ylabel("Portfolio NAV (indexed to 1.0)", fontsize=12)
    ax1.set_title(f"FinEdge – Backtest: {results['label']} vs Equal-Weight Benchmark "
                  f"(2019–2021)", fontsize=13, fontweight="bold")
    ax1.legend(fontsize=10)
    ax1.grid(True, linestyle="--", alpha=0.35)

    # ── Lower: Drawdown ───────────────────────────────────────────────────────
    ax2.fill_between(dd_opt.index, dd_opt.values, 0,
                     alpha=0.5, color="#1a7abd", label="Optimised Drawdown")
    ax2.fill_between(dd_eq.index, dd_eq.values, 0,
                     alpha=0.35, color="#e07b00", label="Equal-Wt Drawdown")
    ax2.set_ylabel("Drawdown (%)", fontsize=11)
    ax2.set_xlabel("Date", fontsize=11)
    ax2.legend(fontsize=9)
    ax2.grid(True, linestyle="--", alpha=0.35)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"[PLOT] Cumulative return comparison saved → {save_path}")
