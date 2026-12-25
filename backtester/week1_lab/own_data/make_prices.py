"""Write lab_prices.csv: five days of one stock, straight from the raw NSE files.

Raw prices, not adjusted ones: these are the rupees a buyer actually paid that week.
Run from the repo root after the data download: python backtester/week1_lab/own_data/make_prices.py
"""
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "data"))

from adjust import load_actions  # noqa: E402
from download import raw_files  # noqa: E402
from parse import parse_days  # noqa: E402

SYMBOL, FIRST_DAY = "RELIANCE", date(2022, 1, 3)

dates = [d for d in raw_files() if d >= FIRST_DAY][:5]        # five sessions in a row
days = parse_days(dates=set(dates))
days = days[(days["symbol"] == SYMBOL) & (days["series"] == "EQ")].sort_values("date")
if len(days) != 5:
    raise SystemExit(f"expected 5 rows, found {len(days)}")

actions = load_actions(set(days["issuer"]))
clash = actions[actions["ex_date"].between(days["date"].min(), days["date"].max())]
if len(clash):
    raise SystemExit(f"corporate action inside the window:\n{clash}")

days[["date", "open", "close"]].to_csv(HERE / "lab_prices.csv", index=False,
                                       date_format="%Y-%m-%d", float_format="%.2f",
                                       lineterminator="\n")
print((HERE / "lab_prices.csv").read_text())
