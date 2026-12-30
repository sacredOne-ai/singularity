"""Run both strategies on our own NSE data, through the same engine.

    python backtester/real_data.py [--fee 0.001] [--slippage 0]

Writes its working files to backtester/real_data/ (not in git) and prints a summary.
This checks that the engine copes with real gaps. It is not evidence about the
strategies: see "Moving to our 60 stocks" in week2_lab/DESIGN.md.
"""
import argparse
import subprocess
import sys
from pathlib import Path

import pandas as pd

import engine

HERE = Path(__file__).resolve().parent
CLEAN = HERE.parent / "data" / "clean"
OUT = HERE / "real_data"
COLUMNS = ["date", "ticker", "open", "high", "low", "close", "volume"]

# The stocks were chosen using their first 60 sessions, so trading starts after them.
FORMATION_SESSIONS = 60
CASH = 10_000_000               # large enough that whole shares hardly matter
STRATEGIES = {"hold": [], "cross": ["--short", "20", "--long", "50"]}

# Gaps that other_series.csv doesn't explain, each looked up in the raw NSE files.
DELISTED = {"HDFC": "2023-07-13", "PEL": "2025-09-23"}
# EMBDL traded on only one day a week for a while; NSE's file has no row on the others.
NO_ROW_AT_NSE = {"EMBDL": ("2026-04-10", "2026-05-05")}


def explain_gaps(prices, other_series):
    """One row per explained gap. Unexplained ones are left out, so the engine stops."""
    days = sorted(prices["date"].unique())
    present = set(zip(prices["date"], prices["ticker"]))
    elsewhere = set(zip(other_series["date"], other_series["ticker"]))
    rows = []
    for ticker in sorted(prices["ticker"].unique()):
        gone = DELISTED.get(ticker, "9999")
        first, last = NO_ROW_AT_NSE.get(ticker, ("9999", "0000"))
        for day in days:
            if (day, ticker) in present:
                continue
            if day == gone:
                rows.append((day, ticker, "delisted"))
            elif day < gone and ((day, ticker) in elsewhere or first <= day <= last):
                rows.append((day, ticker, "no_trade"))
    return pd.DataFrame(rows, columns=["date", "ticker", "reason"])


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fee", type=float, default=0.001)
    parser.add_argument("--slippage", type=float, default=0.0)
    args = parser.parse_args()

    table = pd.read_parquet(CLEAN / "prices.parquet", columns=COLUMNS)
    table["date"] = table["date"].dt.strftime("%Y-%m-%d")
    start = sorted(table["date"].unique())[FORMATION_SESSIONS]
    table = table[table["date"] >= start]
    other = pd.read_csv(CLEAN / "other_series.csv", dtype=str)

    OUT.mkdir(exist_ok=True)
    table.to_csv(OUT / "prices.csv", index=False)
    explain_gaps(table, other).to_csv(OUT / "gaps.csv", index=False)
    prices, gaps = engine.read_prices(OUT / "prices.csv"), engine.read_gaps(OUT / "gaps.csv")
    print(f"{table['ticker'].nunique()} stocks, {len(prices)} sessions, {min(prices)} to "
          f"{max(prices)}; {len(gaps)} explained gaps; starting cash {CASH:,}; "
          f"fee {args.fee:g}, slippage {args.slippage:g}")

    for name, options in STRATEGIES.items():
        weights = OUT / f"weights_{name}.csv"
        subprocess.run([sys.executable, HERE / "week2_lab" / "strategy", "--data",
                        OUT / "prices.csv", "--out", weights, "--mode", name, *options], check=True)
        events = engine.run(prices, engine.read_weights(weights), args.fee, args.slippage,
                            CASH, gaps)
        (OUT / f"ledger_{name}.txt").write_text(
            "".join(engine.to_text(e) + "\n" for e in events), encoding="utf-8")
        fills = [e for e in events if isinstance(e, engine.Fill)]
        settled = [e for e in events if isinstance(e, engine.Settle)]
        final = [e for e in events if isinstance(e, engine.Day)][-1].equity
        print(f"{name:6} final equity {final:,.2f} ({final / CASH - 1:+.1%}); {len(fills)} fills; "
              f"fees {sum(f.fee for f in fills):,.2f}; settled at delisting: "
              f"{', '.join(f'{s.shares} {s.ticker} at {s.price:.2f}' for s in settled) or 'none'}")


if __name__ == "__main__":
    main()
