"""
metrics.py
----------
FinEdge – Risk-Based Investment Recommendation Engine

Computes annualised financial metrics for individual stocks and portfolios.
All calculations assume:
  - 252 trading days per year
  - Risk-free rate of 6 % per annum (RBI benchmark approximation)
"""

import numpy as np
import pandas as pd

# ─── Constants ───────────────────────────────────────────────────────────────
TRADING_DAYS   = 252       # Standard trading days per year (NSE calendar)
RISK_FREE_RATE = 0.06      # Annual risk-free rate (6 % – approximates Indian T-bill yield)


# ─────────────────────────────────────────────────────────────────────────────
# Individual stock metrics
# ─────────────────────────────────────────────────────────────────────────────

def annualised_return(log_returns: pd.Series) -> float:
    """
    Convert mean daily log return to an annualised simple return.

    Annualised log return  = μ_daily × 252
    Annualised simple ret  = exp(annualised log return) − 1

    Using the exponential form avoids underestimation that arises from the
    simple-return approximation (r ≈ log(1+r)) at higher return levels.
    """
    mu_daily        = log_returns.mean()
    ann_log_return  = mu_daily * TRADING_DAYS
    return float(np.exp(ann_log_return) - 1)


def annualised_volatility(log_returns: pd.Series) -> float:
    """
    Annualised standard deviation of daily log returns.

    σ_annual = σ_daily × √252

    This uses the sample std (ddof=1) for an unbiased estimate.
    """
    return float(log_returns.std(ddof=1) * np.sqrt(TRADING_DAYS))


def sharpe_ratio(ann_ret: float, ann_vol: float,
                 rfr: float = RISK_FREE_RATE) -> float:
    """
    Sharpe Ratio = (Annualised Return − Risk-Free Rate) / Annualised Volatility

    Measures excess return per unit of total risk. Higher is better.
    Returns NaN when volatility is zero (or near-zero) to prevent division errors.
    """
    if ann_vol < 1e-9:
        return np.nan
    return (ann_ret - rfr) / ann_vol


def compute_stock_metrics(returns_df: pd.DataFrame,
                          rfr: float = RISK_FREE_RATE) -> pd.DataFrame:
    """
    Compute annualised Return, Volatility, and Sharpe Ratio for every stock
    in the returns pivot table.

    Parameters
    ----------
    returns_df : pd.DataFrame
        Wide-format daily log-return DataFrame (rows=Date, columns=Symbol).
    rfr        : float
        Risk-free rate (annual).

    Returns
    -------
    metrics_df : pd.DataFrame
        One row per stock with columns:
        ['Annualised_Return', 'Annualised_Volatility', 'Sharpe_Ratio']
    """
    records = {}
    for symbol in returns_df.columns:
        series   = returns_df[symbol].dropna()
        ann_ret  = annualised_return(series)
        ann_vol  = annualised_volatility(series)
        sr       = sharpe_ratio(ann_ret, ann_vol, rfr)
        records[symbol] = {
            "Annualised_Return":     ann_ret,
            "Annualised_Volatility": ann_vol,
            "Sharpe_Ratio":          sr,
        }

    metrics_df = pd.DataFrame.from_dict(records, orient="index")
    metrics_df.index.name = "Symbol"
    return metrics_df


# ─────────────────────────────────────────────────────────────────────────────
# Portfolio-level metrics
# ─────────────────────────────────────────────────────────────────────────────

def portfolio_performance(weights: np.ndarray,
                          mean_returns: np.ndarray,
                          cov_matrix: np.ndarray,
                          rfr: float = RISK_FREE_RATE
                          ) -> tuple[float, float, float]:
    """
    Compute annualised Return, Volatility, and Sharpe Ratio for a portfolio.

    Portfolio Return     = wᵀ μ × 252                  (linear combination of mean log-returns)
    Portfolio Variance   = wᵀ Σ w × 252                (quadratic form of covariance matrix)
    Portfolio Volatility = √(Portfolio Variance)

    Parameters
    ----------
    weights      : 1-D array of portfolio weights (must sum to 1).
    mean_returns : 1-D array of annualised daily mean log-returns per stock.
    cov_matrix   : Annualised covariance matrix (n × n).
    rfr          : Annual risk-free rate.

    Returns
    -------
    (port_return, port_vol, port_sharpe)
    """
    w = np.array(weights)

    # Expected portfolio return (annualised)
    port_return = float(np.dot(w, mean_returns) * TRADING_DAYS)

    # Portfolio variance: quadratic form; multiply by 252 if cov is daily
    # Here we accept an already-annualised covariance matrix
    port_var = float(np.dot(w, np.dot(cov_matrix, w)))
    port_vol = float(np.sqrt(port_var))

    # Sharpe ratio with numerical guard
    port_sharpe = sharpe_ratio(port_return, port_vol, rfr)

    return port_return, port_vol, port_sharpe


def compute_covariance_matrix(returns_df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute the annualised covariance matrix of log-returns.

    Σ_annual = Σ_daily × 252

    Uses pandas default (ddof=1) sample covariance.
    """
    return returns_df.cov() * TRADING_DAYS


# ─────────────────────────────────────────────────────────────────────────────
# Pretty-print helpers
# ─────────────────────────────────────────────────────────────────────────────

def print_stock_metrics(metrics_df: pd.DataFrame) -> None:
    """Display a formatted table of per-stock metrics."""
    print("\n" + "─" * 65)
    print(f"{'Symbol':<15} {'Ann. Return':>12} {'Ann. Vol':>12} {'Sharpe':>10}")
    print("─" * 65)
    for sym, row in metrics_df.iterrows():
        print(f"{sym:<15} "
              f"{row['Annualised_Return']:>11.2%} "
              f"{row['Annualised_Volatility']:>11.2%} "
              f"{row['Sharpe_Ratio']:>10.3f}")
    print("─" * 65)
