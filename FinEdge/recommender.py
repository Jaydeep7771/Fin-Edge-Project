"""
recommender.py
--------------
FinEdge – Risk-Based Investment Recommendation Engine

Maps a user's risk profile (Low / Medium / High) to a pre-computed
optimal portfolio and presents actionable investment advice.
"""

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


# ─────────────────────────────────────────────────────────────────────────────
# Core Recommender
# ─────────────────────────────────────────────────────────────────────────────

def recommend_portfolio(risk_profile: str,
                        min_vol_port: dict,
                        med_risk_port: dict,
                        max_sr_port: dict,
                        capital: float = 500_000.0) -> dict:
    """
    Return the recommended portfolio for the given risk appetite.

    Risk Profile → Strategy:
      "Low"    → Minimum Volatility Portfolio (capital preservation focus)
      "Medium" → Balanced Efficient Frontier Portfolio (balanced growth)
      "High"   → Maximum Sharpe Ratio Portfolio (return maximisation)

    Parameters
    ----------
    risk_profile  : str    – one of {"Low", "Medium", "High"} (case-insensitive)
    min_vol_port  : dict   – output of optimizer.min_volatility_portfolio()
    med_risk_port : dict   – output of optimizer.medium_risk_portfolio()
    max_sr_port   : dict   – output of optimizer.max_sharpe_portfolio()
    capital       : float  – investment amount in INR (default ₹5,00,000)

    Returns
    -------
    result : dict with keys: profile, portfolio, capital_allocation, label
    """
    profile_map = {
        "low":    ("Minimum Volatility",       min_vol_port),
        "medium": ("Balanced (Moderate Risk)", med_risk_port),
        "high":   ("Maximum Sharpe Ratio",     max_sr_port),
    }

    key = risk_profile.strip().lower()
    if key not in profile_map:
        raise ValueError(f"risk_profile must be 'Low', 'Medium', or 'High'. Got: {risk_profile!r}")

    label, port = profile_map[key]

    # Allocate capital proportionally to weights (only non-trivial positions)
    allocation = {
        sym: {"weight": w, "amount_inr": round(w * capital, 2)}
        for sym, w in port["weights"].items()
        if w > 0.001       # ignore sub-0.1% positions to avoid noise
    }

    return {
        "profile":            risk_profile.title(),
        "label":              label,
        "return":             port["return"],
        "volatility":         port["volatility"],
        "sharpe":             port["sharpe"],
        "weights":            port["weights"],
        "capital_allocation": allocation,
        "capital":            capital,
    }


# ─────────────────────────────────────────────────────────────────────────────
# Pretty-Print
# ─────────────────────────────────────────────────────────────────────────────

def print_recommendation(rec: dict) -> None:
    """Display a formatted recommendation report to stdout."""
    sep = "═" * 65
    print(f"\n{sep}")
    print(f"  FinEdge – Investment Recommendation")
    print(f"  Risk Profile : {rec['profile']}  ({rec['label']})")
    print(sep)
    print(f"  Expected Annual Return   : {rec['return']:>8.2%}")
    print(f"  Expected Annual Volatility: {rec['volatility']:>7.2%}")
    print(f"  Sharpe Ratio             : {rec['sharpe']:>8.3f}")
    print(f"\n  Capital Allocation (₹{rec['capital']:,.0f})")
    print(f"  {'Stock':<15} {'Weight':>8}  {'Amount (₹)':>14}")
    print("  " + "─" * 42)
    for sym, info in sorted(rec["capital_allocation"].items(),
                            key=lambda x: -x[1]["weight"]):
        print(f"  {sym:<15} {info['weight']:>7.2%}  {info['amount_inr']:>14,.2f}")
    print(sep + "\n")


# ─────────────────────────────────────────────────────────────────────────────
# Visualisation: Pie Chart
# ─────────────────────────────────────────────────────────────────────────────

def plot_allocation_pie(rec: dict,
                        save_path: str = "allocation_pie.png") -> None:
    """
    Generate a portfolio allocation pie chart for the recommendation.

    Stocks with weight < 1 % are grouped into 'Others' for clarity.
    """
    alloc   = rec["capital_allocation"]
    labels  = list(alloc.keys())
    weights = [alloc[s]["weight"] for s in labels]

    # Group very small slices
    threshold = 0.01
    other_w   = sum(w for w in weights if w < threshold)
    filtered_labels  = [l for l, w in zip(labels, weights) if w >= threshold]
    filtered_weights = [w for w in weights if w >= threshold]

    if other_w > 1e-4:
        filtered_labels.append("Others")
        filtered_weights.append(other_w)

    # Choose a colour palette
    cmap   = plt.cm.get_cmap("tab20", len(filtered_labels))
    colors = [cmap(i) for i in range(len(filtered_labels))]

    fig, ax = plt.subplots(figsize=(9, 7))
    wedges, texts, autotexts = ax.pie(
        filtered_weights,
        labels=filtered_labels,
        autopct=lambda p: f"{p:.1f}%" if p > 2 else "",
        startangle=140,
        colors=colors,
        pctdistance=0.82,
        wedgeprops={"edgecolor": "white", "linewidth": 1.2},
    )

    for at in autotexts:
        at.set_fontsize(8)

    ax.set_title(
        f"Portfolio Allocation – {rec['profile']} Risk\n"
        f"(₹{rec['capital']:,.0f} | Expected Return: {rec['return']:.2%}  "
        f"Vol: {rec['volatility']:.2%}  SR: {rec['sharpe']:.2f})",
        fontsize=12, fontweight="bold", pad=18,
    )
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"[PLOT] Allocation pie chart saved → {save_path}")


# ─────────────────────────────────────────────────────────────────────────────
# Risk vs Return Scatter (individual stocks)
# ─────────────────────────────────────────────────────────────────────────────

def plot_risk_return_scatter(metrics_df: pd.DataFrame,
                             save_path: str = "risk_return_scatter.png") -> None:
    """
    Scatter plot of individual stock risk (x) vs return (y).

    Colour encodes the Sharpe Ratio. Points are labelled with ticker symbols.
    """
    fig, ax = plt.subplots(figsize=(12, 7))

    sc = ax.scatter(
        metrics_df["Annualised_Volatility"] * 100,
        metrics_df["Annualised_Return"]     * 100,
        c=metrics_df["Sharpe_Ratio"],
        cmap="coolwarm",
        s=120,
        edgecolors="k",
        linewidths=0.5,
        zorder=3,
    )
    cbar = plt.colorbar(sc, ax=ax)
    cbar.set_label("Sharpe Ratio", fontsize=11)

    # Label each stock
    for sym, row in metrics_df.iterrows():
        ax.annotate(
            sym,
            (row["Annualised_Volatility"] * 100, row["Annualised_Return"] * 100),
            textcoords="offset points",
            xytext=(5, 4),
            fontsize=7.5,
            color="#333333",
        )

    ax.axhline(0, color="grey", linestyle="--", linewidth=0.8)
    ax.set_xlabel("Annualised Volatility (%)", fontsize=13)
    ax.set_ylabel("Annualised Return (%)",     fontsize=13)
    ax.set_title("FinEdge – Individual Stock Risk vs Return",
                 fontsize=14, fontweight="bold")
    ax.grid(True, linestyle="--", alpha=0.35)
    plt.tight_layout()
    plt.savefig(save_path, dpi=150)
    plt.close()
    print(f"[PLOT] Risk-Return scatter saved → {save_path}")
