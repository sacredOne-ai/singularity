"""Week 1, Guide 01: the practice loop on our own five days.

Prints: date trade shares fee cash equity simple% log%

Changes from ../practice/run.py: our own plan; the whole file is checked before
anything is printed (this fixes bug E); and cash may never go below zero.
"""
import csv
import math
import sys
from datetime import datetime

START_CASH = 30000.0
FEE_RATE = 0.001            # 0.1% of the money traded, on every buy and every sale
SHARES = 10
BUY_DAY = 2
SELL_DAY = 4
DAYS = 5


def read_price(text, day):
    try:
        price = float(text)
    except (TypeError, ValueError):
        price = math.nan
    if not (math.isfinite(price) and price > 0):
        sys.exit(f"Bad price on {day}")
    return price


def read_date(text):
    try:
        day = datetime.strptime(text or "", "%Y-%m-%d").date()
    except ValueError:
        day = None
    if day is None or day.isoformat() != text:      # strptime alone would accept 2022-1-3
        sys.exit(f'Bad date "{text}": expected YYYY-MM-DD')
    return day


def read_days(path):
    """Return [(date, open, close), ...], or stop with a message."""
    with open(path, encoding="utf-8-sig", newline="") as file:
        days = [(read_date(row["date"]), read_price(row["open"], row["date"]),
                 read_price(row["close"], row["date"])) for row in csv.DictReader(file)]
    for (earlier, *_), (later, *_) in zip(days, days[1:]):
        if later == earlier:
            sys.exit(f"Repeated date {later}")
        if later < earlier:
            sys.exit(f"Dates out of order: {later} after {earlier}")
    if len(days) != DAYS:
        sys.exit(f"Expected {DAYS} dates, found {len(days)}")
    return days


def plan(day_number):
    """Shares to trade: positive buys, negative sells.

    It sees only the day number, so it cannot use a price from the future.
    """
    return {BUY_DAY: SHARES, SELL_DAY: -SHARES}.get(day_number, 0)


def main():
    cash, shares, yesterday = START_CASH, 0, None
    for day_number, (day, open_price, close) in enumerate(read_days("lab_prices.csv"), start=1):
        trade = plan(day_number)
        traded = trade * open_price             # negative for a sale, so cash goes up
        fee = abs(traded) * FEE_RATE
        cash -= traded + fee
        if cash < 0:
            sys.exit(f"Not enough cash on {day}: short by {-cash:.2f}")
        shares += trade
        equity = cash + shares * close

        returns = "NA NA"
        if yesterday is not None:
            growth = close / yesterday
            returns = f"{100 * (growth - 1):.2f} {100 * math.log(growth):.2f}"
        print(f"{day} {trade} {shares} {fee:.2f} {cash:.2f} {equity:.2f} {returns}")
        yesterday = close


if __name__ == "__main__":
    main()
