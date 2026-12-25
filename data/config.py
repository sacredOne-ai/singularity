"""Paths, dates and settings shared by every step of the data pipeline."""
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parent
RAW = DATA / "raw"                  # downloads, exactly as received; never edited, not in git
CLEAN = DATA / "clean"              # what the pipeline produces; committed
REFERENCE = DATA / "reference"      # the chosen universe; committed
CLEAN.mkdir(exist_ok=True)

PRICES = CLEAN / "prices.parquet"
PRICES_CSV = CLEAN / "prices.csv"
OTHER_SERIES = CLEAN / "other_series.csv"
ACTIONS = CLEAN / "actions.csv"
SYMBOL_MAP = CLEAN / "symbol_map.csv"
FLAGS = CLEAN / "flags.csv"
BUILD_INFO = CLEAN / "build_info.json"
UNIVERSE = REFERENCE / "universe.csv"

# Fixed, not "today minus five years": a moving start date would give a
# different dataset each time somebody rebuilds.
START = date(2021, 12, 25)
UDIFF_FROM = date(2024, 7, 8)       # NSE switched file formats on this day

PAUSE = 1.0                         # seconds between requests; never in parallel
MISSING_STATUSES = {404}            # NSE's answer for a day with no session

UA = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Accept": "*/*",
}

CONTRACT_COLUMNS = ["date", "ticker", "open", "high", "low", "close", "volume"]
