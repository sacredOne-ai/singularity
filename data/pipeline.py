"""Command line for the data pipeline.

    python data/pipeline.py build              rebuild everything (resumes a part-done download)
    python data/pipeline.py build --offline    the same, from files already in data/raw/
    python data/pipeline.py update             add the newest days; needs no raw history
    python data/pipeline.py export [PATH]      write prices.csv in the Contract 1 format
    python data/pipeline.py verify             compare with Yahoo Finance
    python data/pipeline.py universe           choose the stocks again (changes the dataset!)
"""
import argparse
import json
import logging
from datetime import date, timedelta

import pandas as pd

import checks
import download
from adjust import adjust, load_actions
from config import (ACTIONS, BUILD_INFO, CONTRACT_COLUMNS, FLAGS, OTHER_SERIES, PRICES,
                    PRICES_CSV, START, SYMBOL_MAP, UNIVERSE)
from parse import parse_days
from universe import build_universe

log = logging.getLogger("pipeline")
RAW_NAMES = {c: f"raw_{c}" for c in ("open", "high", "low", "close", "volume")}
RAW_COLUMNS = ["date", "issuer", "symbol", "isin", *RAW_NAMES.values()]
STORED = [*CONTRACT_COLUMNS, *RAW_NAMES.values(), "factor", "symbol", "isin", "issuer"]
LOOK_BACK = timedelta(days=14)      # `update` retries holes this recent


def finish(raw, other):
    """Adjust, name, check and store. Shared by build and update, so they agree."""
    actions = load_actions(set(raw["issuer"]))
    df = adjust(raw, actions)
    # One name per company: the symbol it trades under now.
    latest = df.groupby("issuer")["symbol"].last()
    df["ticker"] = df["issuer"].map(latest)
    other = other.assign(ticker=other["issuer"].map(latest)).dropna(subset="ticker")
    df = df[STORED].sort_values(["date", "ticker"], ignore_index=True)

    found = checks.run_all(df, actions, other)
    symbol_map = (df.groupby(["ticker", "issuer", "symbol", "isin"])["date"]
                  .agg(first_date="min", last_date="max").reset_index()
                  .sort_values(["ticker", "first_date"]))

    df.to_parquet(PRICES, index=False)
    other[["date", "issuer", "ticker", "series"]].sort_values(["date", "ticker"]).to_csv(
        OTHER_SERIES, index=False, date_format="%Y-%m-%d")
    actions.to_csv(ACTIONS, index=False, date_format="%Y-%m-%d")
    symbol_map.to_csv(SYMBOL_MAP, index=False, date_format="%Y-%m-%d")
    found.to_csv(FLAGS, index=False, date_format="%Y-%m-%d")
    BUILD_INFO.write_text(json.dumps({
        "built_on": date.today().isoformat(),
        "first_date": f"{df['date'].min():%Y-%m-%d}", "last_date": f"{df['date'].max():%Y-%m-%d}",
        "stocks": int(df["ticker"].nunique()), "sessions": int(df["date"].nunique()),
        "rows": len(df), "flags": found["check"].value_counts().sort_index().to_dict(),
    }, indent=2) + "\n")
    export()
    log.info("%s", BUILD_INFO.read_text())
    must_fix = found[found["note"].str.contains("FIX THE PARSER|FIND OUT WHY")]
    if len(must_fix):
        log.warning("needs a person:\n%s", must_fix.to_string(index=False))
    return df


def split_series(days):
    """EQ rows become prices; other series are remembered only to explain gaps."""
    eq = days[days["series"] == "EQ"].rename(columns=RAW_NAMES)[RAW_COLUMNS]
    return eq, days.loc[days["series"] != "EQ", ["date", "issuer", "series"]]


def fetch(start):
    failed = download.download_bhavcopies(start)
    if failed:
        raise SystemExit(f"{len(failed)} day(s) failed to download; run again. Nothing was changed.")
    download.download_actions()


def build(offline=False):
    if not offline:
        fetch(START)
    if not UNIVERSE.exists():
        build_universe()
    issuers = set(pd.read_csv(UNIVERSE)["issuer"])
    return finish(*split_series(parse_days(issuers)))


def update(offline=False):
    stored = pd.read_parquet(PRICES)
    other = pd.read_csv(OTHER_SERIES, parse_dates=["date"])
    since = stored["date"].max().date() - LOOK_BACK
    if not offline:
        fetch(since)
    have = set(stored["date"].dt.date)
    dates = {d for d in download.raw_files() if d >= since and d not in have}
    if dates:
        eq, new_other = split_series(parse_days(set(pd.read_csv(UNIVERSE)["issuer"]), dates))
        stored = pd.concat([stored[RAW_COLUMNS], eq], ignore_index=True)
        other = pd.concat([other[["date", "issuer", "series"]], new_other], ignore_index=True)
    log.info("new sessions: %s", sorted(map(str, dates)) or "none")
    return finish(stored[RAW_COLUMNS], other[["date", "issuer", "series"]])


def export(path=PRICES_CSV):
    """The Contract 1 file: date,ticker,open,high,low,close,volume."""
    df = pd.read_parquet(PRICES, columns=CONTRACT_COLUMNS)
    df.to_csv(path, index=False, date_format="%Y-%m-%d", float_format="%.4f")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "update"):
        sub.add_parser(name).add_argument("--offline", action="store_true")
    sub.add_parser("export").add_argument("path", nargs="?", default=PRICES_CSV)
    sub.add_parser("verify")
    sub.add_parser("universe")
    args = parser.parse_args()
    if args.command == "build":
        build(args.offline)
    elif args.command == "update":
        update(args.offline)
    elif args.command == "export":
        export(args.path)
    elif args.command == "universe":
        print(build_universe().to_string(index=False))
    else:
        import second_source
        second_source.verify()


if __name__ == "__main__":
    main()
