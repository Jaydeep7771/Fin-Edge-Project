"""
optimizer.py
------------
FinEdge – Risk-Based Investment Recommendation Engine

Implements Modern Portfolio Theory (MPT) optimisation:
  - Monte Carlo simulation of 10,000 random portfolios (Efficient Frontier)
  - Minimum Volatility Portfolio
  - Maximum Sharpe Ratio Portfolio
  - Efficient Frontier visualisation
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.optimize import minimize

from metrics import (
    portfolio_performance,
    compute_covariance_matrix,
    RISK_FREE_RATE,
    TRADING_DAYS,
)


# ─────────────────────────────────────────────────────────────────────────────
# Monte Carlo Simulation
# ─────────────────────────────────────────────────────────────────────────────

def simulate_portfolios(returns_df: pd.DataFrame,
                        n_simulations: int = 10_000,
                        rfr: float = RISK_FREE_RATE,
                        seed: int = 42
                        ) -> pd.DataFrame:
    """
    Generate `n_simulations` random portfolios and record their
    (Return, Volatility, Sharpe Ratio, Weights).

    Random weights are drawn from a Dirichlet distribution, which
    automatically enforces w_i >= 0 and Σw_i = 1.

    Returns a DataFrame with columns:
        Return, Volatility, Sharpe, w_<Symbol>, ...
    """
    np.random.seed(seed)

    n_assets     = returns_df.shape[1]
    symbols      = returns_df.columns.tolist()
    mean_returns = returns_df.mean()
    cov_matrix   = compute_covariance_matrix(returns_df)

    results = {
        "Return":     np.empty(n_simulations),
        "Volatility": np.empty(n_simulations),
        "Sharpe":     np.empty(n_simulations),
    }
    weight_matrix = np.empty((n_simulations, n_assets))

    for i in range(n_simulations):
        # Dirichlet sample: uniform prior over the simplex
        w = np.random.dirichlet(np.ones(n_assets))

        ret, vol, sr = portfolio_performance(w, mean_returns.values,
                                             cov_matrix.values, rfr)
        results["Return"][i]     = ret
        results["Volatility"][i] = vol
        results["Sharpe"][i]     = sr
        weight_matrix[i]         = w

    sim_df = pd.DataFrame(results)
    weight_df = pd.DataFrame(weight_matrix,
                             columns=[f"w_{s}" for s in symbols])
    return pd.concat([sim_df, weight_df], axis=1)


# ─────────────────────────────────────────────────────────────────────────────
# Scipy Optimisation Helpers
# ─────────────────────────────────────────────────────────────────────────────

def _build_constraints_and_bounds(n_assets: int):
    """Standard MPT constraints: weights sum to 1, no short selling."""
    constraints = ({"type": "eq", "fun": lambda w: np.sum(w) - 1.0},)
    bounds      = tuple((0.0, 1.0) for _ in range(n_assets))
    return constraints, bounds


def _initial_weights(n_assets: int) -> np.ndarray:
    """Equal-weight starting point for the optimiser."""
    return np.full(n_assets, 1.0 / n_assets)


def _neg_sharpe(weights, mean_returns, cov_matrix, rfr):
    """Objective: minimise negative Sharpe (= maximise Sharpe)."""
    _, _, sr = portfolio_performance(weights, mean_returns, cov_matrix, rfr)
    return -sr


def _portfolio_vol(weights, mean_returns, cov_matrix, rfr):
    """Objective: minimise portfolio volatility."""
    _, vol, _ = portfolio_performance(weights, mean_returns, cov_matrix, rfr)
    return vol


# ─────────────────────────────────────────────────────────────────────────────
# Optimised Portfolios
# ─────────────────────────────────────────────────────────────────────────────

def max_sharpe_portfolio(returns_df: pd.DataFrame,
                         rfr: float = RISK_FREE_RATE) -> dict:
    """
    Solve for portfolio weights that maximise the Sharpe Ratio.

    Uses Sequential Least-Squares Programming (SLSQP) – the standard
    algorithm for constrained portfolio optimisation.

    Returns a dict with keys: weights, return, volatility, sharpe, symbols.
    """
    n       = returns_df.shape[1]
    mu      = returns_df.mean().values
    cov     = compute_covariance_matrix(returns_df).values
    cons, bounds = _build_constraints_and_bounds(n)

    result = minimize(
        _neg_sharpe, _initial_weights(n),
        args=(mu, cov, rfr),
        method="SLSQP",
        bounds=bounds,
        constraints=cons,
        options={"ftol": 1e-12, "maxiter": 1000},
    )

    w                   = result.x
    ret, vol, sr        = portfolio_performance(w, mu, cov, rfr)
    return {
        "weights":    dict(zip(returns_df.columns, w)),
        "return":     ret,
        "volatility": vol,
        "sharpe":     sr,
        "symbols":    returns_df.columns.tolist(),
    }


def min_volatility_portfolio(returns_df: pd.DataFrame,
                             rfr: float = RISK_FREE_RATE) -> dict:
    """
    Solve for portfolio weights that minimise total volatility (risk).

    This is the left-most point on the Efficient Frontier – ideal for
    capital preservation and risk-averse investors.
    """
    n       = returns_df.shape[1]
    mu      = returns_df.mean().values
    cov     = compute_covariance_matrix(returns_df).values
    cons, bounds = _build_constraints_and_bounds(n)

    result = minimize(
        _portfolio_vol, _initial_weights(n),
        args=(mu, cov, rfr),
        method="SLSQP",
        bounds=bounds,
        constraints=cons,
        options={"ftol": 1e-12, "maxiter": 1000},
    )

    w            = result.x
    ret, vol, sr = portfolio_performance(w, mu, cov, rfr)
    return {
        "weights":    dict(zip(returns_df.columns, w)),
        "return":     ret,
        "volatility": vol,
        "sharpe":     sr,
        "symbols":    returns_df.columns.tolist(),
    }


def medium_risk_portfolio(returns_df: pd.DataFrame,
                          sim_df: pd.DataFrame,
                          rfr: float = RISK_FREE_RATE) -> dict:
    """
    Identify a 'balanced' portfolio from the simulation cloud:
    the portfolio closest to the 60th-percentile Sharpe ratio.

    This sits between min-vol (safe) and max-Sharpe (aggressive),
    suiting moderate risk appetite.
    """
    target_sharpe = sim_df["Sharpe"].quantile(0.60)
    idx           = (sim_df["Sharpe"] - target_sharpe).abs().idxmin()
    row           = sim_df.iloc[idx]

    symbols  = returns_df.columns.tolist()
    w_cols   = [f"w_{s}" for s in symbols]
    weights  = row[w_cols].values

    mu  = returns_df.mean().values
    cov = compute_covariance_matrix(returns_df).values
    ret, vol, sr = portfolio_performance(weights, mu, cov, rfr)

    return {
        "weights":    dict(zip(symbols, weights)),
        "return":     ret,
        "volatility": vol,
        "sharpe":     sr,
        "symbols":    symbols,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Efficient Frontier Plot
# ─────────────────────────────────────────────────────────────────────────────

def plot_efficient_frontier(sim_df: pd.DataFrame,
                            min_vol_port: dict,
                            max_sr_port: dict,
                            save_path: str = "efficient_frontier.png") -> None:
    """
    Plot the simulated Efficient Frontier with annotated optimal portfolios.

    Colour-encodes each portfolio dot by its Sharpe Ratio, providing an
    intuitive heat-map of risk-adjusted performance.
    """
    fig, ax = plt.subplots(figsize=(12, 7))

    # ── Scatter: all simulated portfolios ─────────────────────────────────────
    sc = ax.scatter(
        sim_df["Volatility"] * 100,
        sim_df["Return"]     * 100,
        c=sim_df["Sharpe"],
        cmap="RdYlGn",
        alpha=0.55,
        s=8,
        label="_nolegend_",
    )
    cbar = plt.colorbar(sc, ax=ax)
    cbar.set_label("Sharpe Ratio", fontsize=11)

    # ── Min-Volatility marker ─────────────────────────────────────────────────
    ax.scatter(
        min_vol_port["volatility"] * 100,
        min_vol_port["return"]     * 100,
        marker="D",
        color="#1f77b4",
        s=200,
        zorder=5,
        label=f"Min Volatility  (SR={min_vol_port['sharpe']:.2f})",
    )

    # ── Max-Sharpe marker ─────────────────────────────────────────────────────
    ax.scatter(
        max_sr_port["volatility"] * 100,
        max_sr_port["return"]     * 100,
        marker="*",
        color="#d62728",
        s=350,
        zorder=5,
        label=f"Max Sharpe  (SR={max_sr_port['sharpe']:.2f})",
    )

    # ── Capital Market Line (CML) ─────────────────────────────────────────────
    # CML passes through the risk-free rate (y-axis) and the max-Sharpe portfolio
    rfr_pct    = RISK_FREE_RATE * 100
    vol_range  = np.linspace(0, sim_df["Volatility"].max() * 100 * 1.05, 200)
    cml_return = rfr_pct + max_sr_port["sharpe"] * vol_range
    ax.plot(vol_range, cml_return, "k--", linewidth=1.2, label="Capital Market Line")

    # ── Formatting ────────────────────────────────────────────────────────────
    ax.set_xlabel("Annualised Volatility (%)", fontsize=13)
    ax.set_ylabel("Annualised Return (%)", fontsize=13)
    ax.set_title("FinEdge – Efficient Frontier (Monte Carlo, 10,000 Portfolios)",
                 fontsize=14, fontweight="bold")
    ax.legend(fontsize=10)
    ax.grid(True, linestyle="--", alpha=0.4)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"[PLOT] Efficient Frontier saved → {save_path}")
