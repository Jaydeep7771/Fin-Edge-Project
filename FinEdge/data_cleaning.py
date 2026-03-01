"""
data_cleaning.py
----------------
FinEdge – Risk-Based Investment Recommendation Engine

Handles loading, merging, and preprocessing of individual stock CSV files
from the NIFTY-50 dataset (2000–2021).
"""

import os
import glob
import numpy as np
import pandas as pd


# ─────────────────────────────────────────────────────────────────────────────
# 1. Load & Merge
# ─────────────────────────────────────────────────────────────────────────────

def load_stock_data(data_dir: str) -> pd.DataFrame:
    """
    Read all CSV files from `data_dir`, concatenate them into one DataFrame.

    Each file is expected to represent a single stock with columns including:
    Date, Symbol, Open, High, Low, Close, Volume.

    Returns a long-format DataFrame with one row per (Date, Symbol).
    """
    pattern = os.path.join(data_dir, "*.csv")
    files   = sorted(glob.glob(pattern))

    if not files:
        raise FileNotFoundError(f"No CSV files found in: {data_dir}")

    frames = []
    for fp in files:
        try:
            df = pd.read_csv(fp, low_memory=False)
            frames.append(df)
        except Exception as exc:
            print(f"[WARNING] Skipping {fp}: {exc}")

    raw = pd.concat(frames, ignore_index=True)
    print(f"[INFO] Loaded {len(files)} stock files → {len(raw):,} rows total.")
    return raw


# ─────────────────────────────────────────────────────────────────────────────
# 2. Clean & Preprocess
# ─────────────────────────────────────────────────────────────────────────────

def preprocess(df: pd.DataFrame,
               required_cols: list | None = None) -> pd.DataFrame:
    """
    Clean and normalise the raw long-format DataFrame.

    Steps:
      - Parse Date column to datetime
      - Keep only required columns (Date, Symbol, Open, High, Low, Close, Volume)
      - Drop rows where Close is NaN or zero  (can't compute returns)
      - Sort by Symbol then Date
      - Remove duplicate (Date, Symbol) pairs (keep last observation)
    """
    if required_cols is None:
        required_cols = ["Date", "Symbol", "Open", "High", "Low", "Close", "Volume"]

    # ── Normalise column names ────────────────────────────────────────────────
    df.columns = [c.strip() for c in df.columns]

    # ── Parse dates ───────────────────────────────────────────────────────────
    df["Date"] = pd.to_datetime(df["Date"], dayfirst=False, errors="coerce")
    df.dropna(subset=["Date"], inplace=True)

    # ── Keep only required columns (ignore case mismatch with a best-effort map)
    col_map = {c.lower(): c for c in df.columns}
    selected = []
    for need in required_cols:
        found = col_map.get(need.lower())
        if found:
            selected.append(found)
        else:
            print(f"[WARNING] Column '{need}' not found – skipping.")

    df = df[selected].copy()

    # ── Coerce numeric columns ────────────────────────────────────────────────
    for col in ["Open", "High", "Low", "Close", "Volume"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")

    # ── Drop rows where Close is missing or non-positive ─────────────────────
    df.dropna(subset=["Close"], inplace=True)
    df = df[df["Close"] > 0]

    # ── Remove duplicates: keep last record per (Symbol, Date) ───────────────
    df.sort_values(["Symbol", "Date"], inplace=True)
    df.drop_duplicates(subset=["Symbol", "Date"], keep="last", inplace=True)
    df.reset_index(drop=True, inplace=True)

    print(f"[INFO] After cleaning → {len(df):,} rows, "
          f"{df['Symbol'].nunique()} unique symbols, "
          f"date range {df['Date'].min().date()} → {df['Date'].max().date()}.")
    return df


# ─────────────────────────────────────────────────────────────────────────────
# 3. Daily Returns & Pivot
# ─────────────────────────────────────────────────────────────────────────────

def compute_daily_returns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute daily log returns for each symbol:
        r_t = ln(Close_t / Close_{t-1})

    Log returns are preferred in portfolio theory because they are:
      - Time-additive
      - More normally distributed than simple returns

    Returns a WIDE DataFrame:
        Rows    = Date
        Columns = Symbol
        Values  = daily log return
    """
    df = df.sort_values(["Symbol", "Date"])

    # Group by symbol so we never compute returns across symbol boundaries
    df["Return"] = (
        df.groupby("Symbol")["Close"]
          .transform(lambda x: np.log(x / x.shift(1)))
    )

    # Pivot to wide format
    pivot = df.pivot(index="Date", columns="Symbol", values="Return")

    # ── Handle missing data ───────────────────────────────────────────────────
    # Forward-fill (at most 5 consecutive NaNs) to bridge short trading halts,
    # then drop any stock with > 20 % missing observations.
    pivot.ffill(limit=5, inplace=True)

    missing_frac = pivot.isna().mean()
    bad_stocks   = missing_frac[missing_frac > 0.20].index.tolist()
    if bad_stocks:
        print(f"[INFO] Dropping {len(bad_stocks)} stocks with >20% missing data: {bad_stocks}")
        pivot.drop(columns=bad_stocks, inplace=True)

    # Drop remaining rows where ALL values are NaN (e.g., first row per symbol)
    pivot.dropna(how="all", inplace=True)

    # Fill any residual NaNs with 0 (market was open, stock didn't trade → flat)
    pivot.fillna(0, inplace=True)

    print(f"[INFO] Returns pivot: {pivot.shape[0]} trading days × {pivot.shape[1]} stocks.")
    return pivot


# ─────────────────────────────────────────────────────────────────────────────
# 4. Convenience wrapper
# ─────────────────────────────────────────────────────────────────────────────

def load_and_clean(data_dir: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Full pipeline: load → clean → compute returns.

    Returns
    -------
    df_clean   : long-format cleaned price DataFrame
    returns_df : wide-format daily log-return DataFrame
    """
    raw        = load_stock_data(data_dir)
    df_clean   = preprocess(raw)
    returns_df = compute_daily_returns(df_clean)
    return df_clean, returns_df
