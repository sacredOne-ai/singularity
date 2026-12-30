"""Run the backtester on two files and print the ledger.

    python backtester/replay.py prices.csv weights.csv 0.001 0

The numbers are the fee rate and the slippage. Output lines:

    FILL   date ticker shares price fee     shares below 0 is a sale
    SETTLE date ticker shares price         a delisted holding turned into cash
    DAY    date cash equity                 at the close
"""
import argparse
import sys

import engine


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("prices")
    parser.add_argument("weights")
    parser.add_argument("fee", nargs="?", type=float, default=0.001)
    parser.add_argument("slippage", nargs="?", type=float, default=0.0)
    parser.add_argument("--cash", type=float, default=1000.0, help="starting cash")
    parser.add_argument("--gaps", help="CSV of explained missing prices: date,ticker,reason")
    args = parser.parse_args()
    try:
        events = engine.run(engine.read_prices(args.prices), engine.read_weights(args.weights),
                            args.fee, args.slippage, args.cash,
                            engine.read_gaps(args.gaps) if args.gaps else None)
    except (engine.InputError, OSError) as error:
        sys.exit(f"Error: {error}")
    for event in events:
        print(engine.to_text(event))


if __name__ == "__main__":
    main()
