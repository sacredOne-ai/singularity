"""Choose the stocks once, using only what was known at the start of the window.

Picking from today's NIFTY 500 would keep only companies that did well enough to
still be in it (survivorship bias). Instead: rank every NSE share by median daily
traded value over the first 60 sessions, and take evenly spaced ranks from three
bands. Companies that later sank or delisted stay in.
"""
import numpy as np
import pandas as pd

from config import REFERENCE, UNIVERSE
from download import raw_files
from parse import parse_days

FORMATION_DAYS = 60
BANDS = {"large": (1, 100), "mid": (101, 250), "small": (251, 500)}   # traded-value ranks
PER_BAND = 20


def choose(days):
    """`days` holds the formation sessions for the whole market."""
    eq = days[days["series"] == "EQ"]
    stats = eq.groupby("issuer").agg(sessions=("date", "nunique"),
                                     median_value=("value", "median"),
                                     symbol_at_selection=("symbol", "last"))
    stats = stats[stats["sessions"] == days["date"].nunique()]
    stats = stats.sort_values(["median_value", "symbol_at_selection"],
                              ascending=[False, True]).reset_index()
    stats["rank"] = stats.index + 1
    picks = []
    for band, (first, last) in BANDS.items():
        ranks = np.linspace(first, last, PER_BAND).round().astype(int)
        picks.append(stats[stats["rank"].isin(ranks)].assign(band=band))
    return pd.concat(picks)[["issuer", "symbol_at_selection", "band", "rank", "median_value"]]


def build_universe():
    dates = set(list(raw_files())[:FORMATION_DAYS])
    if len(dates) < FORMATION_DAYS:
        raise SystemExit("not enough raw files to choose a universe; run the download first")
    out = choose(parse_days(dates=dates))
    REFERENCE.mkdir(exist_ok=True)
    out.to_csv(UNIVERSE, index=False, float_format="%.0f")
    return out
