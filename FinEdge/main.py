"""
main.py
-------
FinEdge – Risk-Based Investment Recommendation Engine

Entry point. Orchestrates the full pipeline:
  1. Load & clean NIFTY-50 data
  2. Compute financial metrics
  3. Optimise portfolios (Monte Carlo + SLSQP)
  4. Generate recommendations for Low / Medium / High risk profiles
  5. Backtest against equal-weight benchmark
  6. Produce all visualisations
  7. Write app/data.json for the web dashboard  ← KEY STEP

Usage:
    python main.py
    python main.py --data-dir ../dataset --capital 500000
"""

import os
import sys
import json
import argparse
import warnings

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

warnings.filterwarnings("ignore", category=RuntimeWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

from data_cleaning import load_and_clean
from metrics       import compute_stock_metrics, print_stock_metrics
from optimizer     import (
    simulate_portfolios, max_sharpe_portfolio,
    min_volatility_portfolio, medium_risk_portfolio, plot_efficient_frontier,
)
from recommender import (
    recommend_portfolio, print_recommendation,
    plot_allocation_pie, plot_risk_return_scatter,
)
from backtest import (
    train_test_split_returns, run_backtest,
    print_backtest_results, plot_cumulative_returns,
)


# ─────────────────────────────────────────────────────────────────────────────
# CLI Arguments
# ─────────────────────────────────────────────────────────────────────────────

def parse_args():
    parser = argparse.ArgumentParser(description="FinEdge – Investment Recommendation Engine")
    parser.add_argument("--data-dir",    default="../dataset",
                        help="Directory containing per-stock CSV files")
    parser.add_argument("--capital",     type=float, default=500_000.0,
                        help="Investment capital in INR (default: 500000)")
    parser.add_argument("--simulations", type=int,   default=10_000,
                        help="Monte Carlo simulations (default: 10000)")
    parser.add_argument("--output-dir",  default="output",
                        help="Directory for saved plots (default: output/)")
    return parser.parse_args()


# ─────────────────────────────────────────────────────────────────────────────
# JSON serialisation helpers
# ─────────────────────────────────────────────────────────────────────────────

def _f(x):
    """Convert numpy types / NaN → plain Python float or None."""
    if isinstance(x, (np.float32, np.float64, np.float16)):
        x = float(x)
    if isinstance(x, float) and (x != x):
        return None
    return x

def _fd(d):
    return {k: _f(v) for k, v in d.items()}


def build_data_json(metrics_df, sim_df,
                    min_vol_port, med_port, max_sr_port,
                    rec_low, rec_medium, rec_high,
                    bt_low, bt_medium, bt_high):
    """Package all computed results into a JSON-serialisable dict."""
    step    = max(1, len(sim_df) // 2000)
    sim_sub = sim_df.iloc[::step]

    return {
        "metrics": [
            {k: _f(v) for k, v in row.items()}
            for row in metrics_df.reset_index().to_dict(orient="records")
        ],
        "simulations": {
            "volatility": [_f(x) for x in sim_sub["Volatility"].tolist()],
            "returns":    [_f(x) for x in sim_sub["Return"].tolist()],
            "sharpe":     [_f(x) for x in sim_sub["Sharpe"].tolist()],
        },
        "portfolios": {
            "min_vol": {"return": _f(min_vol_port["return"]), "volatility": _f(min_vol_port["volatility"]),
                        "sharpe": _f(min_vol_port["sharpe"]), "weights": _fd(min_vol_port["weights"])},
            "medium":  {"return": _f(med_port["return"]),     "volatility": _f(med_port["volatility"]),
                        "sharpe": _f(med_port["sharpe"]),     "weights": _fd(med_port["weights"])},
            "max_sr":  {"return": _f(max_sr_port["return"]),  "volatility": _f(max_sr_port["volatility"]),
                        "sharpe": _f(max_sr_port["sharpe"]),  "weights": _fd(max_sr_port["weights"])},
        },
        "recommendations": {
            "low":    {"return": _f(rec_low["return"]),    "volatility": _f(rec_low["volatility"]),
                       "sharpe": _f(rec_low["sharpe"]),    "label": rec_low["label"]},
            "medium": {"return": _f(rec_medium["return"]), "volatility": _f(rec_medium["volatility"]),
                       "sharpe": _f(rec_medium["sharpe"]), "label": rec_medium["label"]},
            "high":   {"return": _f(rec_high["return"]),   "volatility": _f(rec_high["volatility"]),
                       "sharpe": _f(rec_high["sharpe"]),   "label": rec_high["label"]},
        },
        "capital_allocation": {
            "low":    {s: {"weight": _f(v["weight"]), "amount_inr": _f(v["amount_inr"])}
                       for s, v in rec_low["capital_allocation"].items()},
            "medium": {s: {"weight": _f(v["weight"]), "amount_inr": _f(v["amount_inr"])}
                       for s, v in rec_medium["capital_allocation"].items()},
            "high":   {s: {"weight": _f(v["weight"]), "amount_inr": _f(v["amount_inr"])}
                       for s, v in rec_high["capital_allocation"].items()},
        },
        "backtest": {
            "low": {
                "dates":       bt_low["nav_optimised"].index.strftime("%Y-%m-%d").tolist(),
                "nav_opt":     [_f(x) for x in bt_low["nav_optimised"].tolist()],
                "nav_eq":      [_f(x) for x in bt_low["nav_equal"].tolist()],
                "metrics_opt": _fd(bt_low["optimised"]),
                "metrics_eq":  _fd(bt_low["equal_weight"]),
            },
            "medium": {
                "dates":       bt_medium["nav_optimised"].index.strftime("%Y-%m-%d").tolist(),
                "nav_opt":     [_f(x) for x in bt_medium["nav_optimised"].tolist()],
                "nav_eq":      [_f(x) for x in bt_medium["nav_equal"].tolist()],
                "metrics_opt": _fd(bt_medium["optimised"]),
                "metrics_eq":  _fd(bt_medium["equal_weight"]),
            },
            "high": {
                "dates":       bt_high["nav_optimised"].index.strftime("%Y-%m-%d").tolist(),
                "nav_opt":     [_f(x) for x in bt_high["nav_optimised"].tolist()],
                "nav_eq":      [_f(x) for x in bt_high["nav_equal"].tolist()],
                "metrics_opt": _fd(bt_high["optimised"]),
                "metrics_eq":  _fd(bt_high["equal_weight"]),
            },
        },
    }


def save_data_json(data: dict, script_dir: str) -> str:
    """Write data.json into the app/ folder."""
    app_dir   = os.path.join(script_dir, "app")
    os.makedirs(app_dir, exist_ok=True)
    json_path = os.path.join(app_dir, "data.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    size_kb = os.path.getsize(json_path) // 1024
    print(f"[INFO] Web dashboard data saved → {json_path}  ({size_kb} KB)")
    return json_path


# ─────────────────────────────────────────────────────────────────────────────
# Banner
# ─────────────────────────────────────────────────────────────────────────────

BANNER = """
╔══════════════════════════════════════════════════════════════╗
║         FinEdge – Risk-Based Investment Recommendation       ║
║              NIFTY-50 | Modern Portfolio Theory              ║
╚══════════════════════════════════════════════════════════════╝
"""


# ─────────────────────────────────────────────────────────────────────────────
# Main Pipeline
# ─────────────────────────────────────────────────────────────────────────────

def main():
    args       = parse_args()
    script_dir = os.path.dirname(os.path.abspath(__file__))
    print(BANNER)

    # ── Output directory ──────────────────────────────────────────────────────
    out_dir = os.path.join(script_dir, args.output_dir)
    os.makedirs(out_dir, exist_ok=True)
    out = lambda fname: os.path.join(out_dir, fname)

    # ── Resolve data directory ────────────────────────────────────────────────
    if os.path.isabs(args.data_dir):
        data_dir = args.data_dir
    else:
        data_dir = os.path.normpath(os.path.join(script_dir, args.data_dir))

    if not os.path.isdir(data_dir):
        sys.exit(
            f"\n[ERROR] Dataset folder not found: {data_dir}\n"
            f"        Use --data-dir to pass the correct path.\n"
            f"        Example:  python main.py --data-dir ../dataset\n"
        )

    # ── STEP 1: Data ──────────────────────────────────────────────────────────
    print("\n══ STEP 1: Loading & Cleaning Data ══")
    df_clean, returns_df = load_and_clean(data_dir)

    # ── STEP 2: Metrics ───────────────────────────────────────────────────────
    print("\n══ STEP 2: Computing Financial Metrics ══")
    metrics_df = compute_stock_metrics(returns_df)
    print_stock_metrics(metrics_df)
    plot_risk_return_scatter(metrics_df, save_path=out("risk_return_scatter.png"))

    # ── STEP 3: Optimisation ──────────────────────────────────────────────────
    print(f"\n══ STEP 3: Portfolio Optimisation ({args.simulations:,} Monte Carlo Runs) ══")
    train_returns, test_returns = train_test_split_returns(returns_df)

    print("  Running Monte Carlo simulation…")
    sim_df = simulate_portfolios(train_returns, n_simulations=args.simulations)

    print("  Solving Maximum Sharpe Ratio portfolio…")
    max_sr_port = max_sharpe_portfolio(train_returns)

    print("  Solving Minimum Volatility portfolio…")
    min_vol_port = min_volatility_portfolio(train_returns)

    print("  Identifying Medium Risk portfolio…")
    med_port = medium_risk_portfolio(train_returns, sim_df)

    plot_efficient_frontier(sim_df, min_vol_port, max_sr_port,
                            save_path=out("efficient_frontier.png"))

    # ── STEP 4: Recommendations ───────────────────────────────────────────────
    print("\n══ STEP 4: Risk-Based Recommendations ══")
    capital    = args.capital
    rec_low    = recommend_portfolio("Low",    min_vol_port, med_port, max_sr_port, capital)
    rec_medium = recommend_portfolio("Medium", min_vol_port, med_port, max_sr_port, capital)
    rec_high   = recommend_portfolio("High",   min_vol_port, med_port, max_sr_port, capital)

    print_recommendation(rec_low)
    print_recommendation(rec_medium)
    print_recommendation(rec_high)

    plot_allocation_pie(rec_low,    save_path=out("allocation_low_risk.png"))
    plot_allocation_pie(rec_medium, save_path=out("allocation_medium_risk.png"))
    plot_allocation_pie(rec_high,   save_path=out("allocation_high_risk.png"))

    # ── STEP 5: Backtest ──────────────────────────────────────────────────────
    print("\n══ STEP 5: Backtesting (2019–2021) ══")
    bt_low    = run_backtest(rec_low["weights"],    test_returns, "Low Risk (Min Volatility)")
    bt_medium = run_backtest(rec_medium["weights"], test_returns, "Medium Risk (Balanced)")
    bt_high   = run_backtest(rec_high["weights"],   test_returns, "High Risk (Max Sharpe)")

    for results, tag in [(bt_low, "low"), (bt_medium, "medium"), (bt_high, "high")]:
        print_backtest_results(results)
        plot_cumulative_returns(results, save_path=out(f"backtest_{tag}_risk.png"))

    # ── STEP 6: Summary Panel ─────────────────────────────────────────────────
    print("\n══ STEP 6: Generating Summary Panel ══")
    _plot_summary_panel(sim_df, min_vol_port, max_sr_port, med_port,
                        metrics_df, save_path=out("summary_panel.png"))

    # ── STEP 7: Write data.json for Web Dashboard ─────────────────────────────
    print("\n══ STEP 7: Writing Web Dashboard Data (app/data.json) ══")
    data      = build_data_json(metrics_df, sim_df,
                                min_vol_port, med_port, max_sr_port,
                                rec_low, rec_medium, rec_high,
                                bt_low, bt_medium, bt_high)
    json_path = save_data_json(data, script_dir)

    # ── Done ──────────────────────────────────────────────────────────────────
    print("\n" + "═" * 65)
    print("  FinEdge pipeline complete!")
    print(f"  Plots     → {out_dir}")
    print(f"  Web data  → {json_path}")
    print()
    print("  To launch the web dashboard, open a NEW terminal and run:")
    print("    cd app")
    print("    python app.py")
    print("  Then open your browser at:  http://localhost:5000")
    print("═" * 65 + "\n")


# ─────────────────────────────────────────────────────────────────────────────
# Summary Panel (2×2 figure)
# ─────────────────────────────────────────────────────────────────────────────

def _plot_summary_panel(sim_df, min_vol_port, max_sr_port, med_port,
                        metrics_df, save_path):
    fig, axes = plt.subplots(2, 2, figsize=(16, 10))
    fig.suptitle("FinEdge – NIFTY-50 Portfolio Optimisation Summary",
                 fontsize=15, fontweight="bold", y=1.01)

    ax = axes[0, 0]
    sc = ax.scatter(sim_df["Volatility"]*100, sim_df["Return"]*100,
                    c=sim_df["Sharpe"], cmap="RdYlGn", alpha=0.4, s=6)
    plt.colorbar(sc, ax=ax, label="Sharpe")
    for port, marker, color, name in [
        (min_vol_port, "D", "#1f77b4", "Min Vol"),
        (med_port,     "s", "#ff7f0e", "Medium"),
        (max_sr_port,  "*", "#d62728", "Max SR"),
    ]:
        ax.scatter(port["volatility"]*100, port["return"]*100,
                   marker=marker, color=color, s=200, zorder=5, label=name)
    ax.set_xlabel("Volatility (%)"); ax.set_ylabel("Return (%)")
    ax.set_title("Efficient Frontier"); ax.legend(fontsize=8)
    ax.grid(True, linestyle="--", alpha=0.3)

    ax = axes[0, 1]
    top_sr = metrics_df["Sharpe_Ratio"].nlargest(10)
    bars   = ax.barh(top_sr.index, top_sr.values,
                     color=plt.cm.RdYlGn(np.linspace(0.3, 0.9, len(top_sr))))
    ax.set_xlabel("Sharpe Ratio"); ax.set_title("Top 10 Stocks – Sharpe Ratio")
    ax.invert_yaxis(); ax.grid(True, linestyle="--", alpha=0.3, axis="x")
    for bar, val in zip(bars, top_sr.values):
        ax.text(bar.get_width()+0.01, bar.get_y()+bar.get_height()/2,
                f"{val:.2f}", va="center", fontsize=8)

    ax = axes[1, 0]
    top_ret = metrics_df["Annualised_Return"].nlargest(10) * 100
    bars    = ax.barh(top_ret.index, top_ret.values,
                      color=plt.cm.Blues(np.linspace(0.4, 0.9, len(top_ret))))
    ax.set_xlabel("Annualised Return (%)"); ax.set_title("Top 10 Stocks – Annualised Return")
    ax.invert_yaxis(); ax.grid(True, linestyle="--", alpha=0.3, axis="x")
    for bar, val in zip(bars, top_ret.values):
        ax.text(bar.get_width()+0.2, bar.get_y()+bar.get_height()/2,
                f"{val:.1f}%", va="center", fontsize=8)

    ax = axes[1, 1]
    vols = metrics_df["Annualised_Volatility"] * 100
    ax.hist(vols, bins=12, color="#5b8db8", edgecolor="white", linewidth=0.8)
    ax.axvline(vols.mean(), color="#d62728", linestyle="--", linewidth=1.5,
               label=f"Mean: {vols.mean():.1f}%")
    ax.set_xlabel("Annualised Volatility (%)"); ax.set_ylabel("Number of Stocks")
    ax.set_title("Volatility Distribution"); ax.legend(fontsize=9)
    ax.grid(True, linestyle="--", alpha=0.3)

    plt.tight_layout()
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"[PLOT] Summary panel saved → {save_path}")


if __name__ == "__main__":
    main()
