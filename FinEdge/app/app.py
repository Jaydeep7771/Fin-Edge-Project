"""
app.py  –  FinEdge Web Application Server
Flask-based web server that serves the FinEdge dashboard.

IMPORTANT: Run  python main.py  first to generate app/data.json,
           then run  python app.py  to start the dashboard.

Run:
    cd app
    python app.py

Then open:  http://localhost:5000
"""

import json
import os
import sys
from flask import Flask, jsonify, render_template, request

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
DATA_PATH  = os.path.join(BASE_DIR, "data.json")

app = Flask(__name__, template_folder="templates", static_folder="static")
app.config["JSON_SORT_KEYS"] = False

# ── Load pre-computed data ────────────────────────────────────────────────────
def load_app_data():
    """Load data.json — exit with a clear message if missing or empty."""
    if not os.path.exists(DATA_PATH):
        print("\n" + "="*60)
        print("  ERROR: app/data.json not found!")
        print()
        print("  You must run the pipeline FIRST to generate it:")
        print()
        print("    1. Open a terminal in the FinEdge/ folder")
        print("    2. Run:  python main.py --data-dir ../dataset")
        print("    3. Wait for the pipeline to finish (~1 minute)")
        print("    4. Then run:  python app/app.py")
        print("="*60 + "\n")
        sys.exit(1)

    try:
        with open(DATA_PATH, "r", encoding="utf-8") as f:
            content = f.read().strip()
            if not content:
                raise ValueError("data.json is empty")
            return json.loads(content)
    except (json.JSONDecodeError, ValueError) as e:
        print("\n" + "="*60)
        print(f"  ERROR: app/data.json is invalid or empty: {e}")
        print()
        print("  Please re-run the pipeline to regenerate it:")
        print("    python main.py --data-dir ../dataset")
        print("="*60 + "\n")
        sys.exit(1)


APP_DATA = load_app_data()


# ─────────────────────────────────────────────────────────────────────────────
# Routes
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/data")
def api_all_data():
    """Return the full pre-computed dataset as JSON."""
    return jsonify(APP_DATA)


@app.route("/api/recommend")
def api_recommend():
    """
    Dynamic recommendation with custom capital.
    Query params:  profile=low|medium|high  &  capital=500000
    """
    profile = request.args.get("profile", "low").lower()
    try:
        capital = float(request.args.get("capital", 500_000))
    except ValueError:
        capital = 500_000.0

    if profile not in ("low", "medium", "high"):
        return jsonify({"error": "profile must be low, medium, or high"}), 400

    port_key = {"low": "min_vol", "medium": "medium", "high": "max_sr"}[profile]
    port     = APP_DATA["portfolios"][port_key]
    rec      = APP_DATA["recommendations"][profile]

    allocation = {
        sym: {"weight": w, "amount_inr": round(w * capital, 2)}
        for sym, w in port["weights"].items()
        if w > 0.001
    }

    return jsonify({
        "profile":    profile.title(),
        "label":      rec["label"],
        "return":     rec["return"],
        "volatility": rec["volatility"],
        "sharpe":     rec["sharpe"],
        "capital":    capital,
        "allocation": allocation,
    })


# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n" + "═"*55)
    print("  FinEdge – Investment Recommendation Engine")
    print("  Dashboard → http://localhost:5000")
    print("═"*55 + "\n")
    app.run(debug=False, port=5000, host="0.0.0.0")
