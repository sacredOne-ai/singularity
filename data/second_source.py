"""Compare the clean table with Yahoo Finance, split-adjusted against split-adjusted.

Writes data/clean/second_source.csv (every disagreement) and prints a summary
plus twenty random rows. It never changes the prices.
"""
import logging
import time

import pandas as pd
import yfinance as yf

from config import CLEAN, PAUSE, PRICES, RAW

log = logging.getLogger("second_source")
CACHE = RAW / "yahoo"
REPORT = CLEAN / "second_source.csv"
TOLERANCE = 0.01                    # closes further apart than 1% are reported
SAMPLE, SEED = 20, 1


def yahoo_close(symbol, start, end):
    """Close adjusted for splits and bonuses but not dividends; cached per end date."""
    path = CACHE / f"{symbol}_{end:%Y%m%d}.csv"
    if not path.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        # auto_adjust=False: the default would also adjust for dividends.
        got = yf.Ticker(symbol).history(start=start, end=end + pd.Timedelta(days=1),
                                        auto_adjust=False, actions=False)
        time.sleep(PAUSE)
        if got.empty:
            return pd.Series(dtype=float)
        got.index = got.index.tz_localize(None).normalize()
        got["Close"].rename_axis("date").to_csv(path)
    return pd.read_csv(path, parse_dates=["date"]).dropna().set_index("date")["Close"]


def compare(ours, theirs, tolerance=TOLERANCE):
    """Match on date and ticker; return (all matched rows, those that disagree)."""
    both = ours.merge(theirs, on=["date", "ticker"])
    both["difference"] = both["close"] / both["yahoo_close"] - 1
    return both, both[both["difference"].abs() > tolerance]


def verify():
    df = pd.read_parquet(PRICES)
    start, end = df["date"].min(), df["date"].max()
    frames, absent = [], []
    for ticker in sorted(df["ticker"].unique()):
        close = yahoo_close(f"{ticker}.NS", start, end)
        if close.empty:
            absent.append(ticker)
            continue
        frames.append(pd.DataFrame({"date": close.index, "ticker": ticker,
                                    "yahoo_close": close.to_numpy()}))
    both, wrong = compare(df[["date", "ticker", "close"]], pd.concat(frames))
    wrong.to_csv(REPORT, index=False, date_format="%Y-%m-%d", float_format="%.4f")

    print(f"{len(both)} closes compared across {both['ticker'].nunique()} stocks; "
          f"{len(wrong)} differ by more than {TOLERANCE:.0%}")
    print("not on Yahoo:", ", ".join(absent) or "none")
    if len(wrong):
        print(wrong.groupby("ticker").agg(rows=("date", "size"), first=("date", "min"),
                                          last=("date", "max"), median=("difference", "median")))
    index_days = yahoo_close("^NSEI", start, end).index
    ours = pd.DatetimeIndex(df["date"].unique())
    print("NIFTY 50 sessions we lack:", [f"{d:%Y-%m-%d}" for d in index_days.difference(ours)])
    print("our sessions the index lacks:", [f"{d:%Y-%m-%d}" for d in ours.difference(index_days)])
    print(f"\n{SAMPLE} random rows (seed {SEED}):")
    print(both.sample(min(SAMPLE, len(both)), random_state=SEED)
          .sort_values(["date", "ticker"]).to_string(index=False))
