"""Week 1, Guide 01: replay one fixed plan over five days of prices.

Prints: date trade shares fee cash equity simple% log%

Known bug, kept on purpose (test E): it counts rows, not dates, so a repeated
line shifts the plan by a day. ../own_data/run.py has the fix.
"""
import csv
import math
import sys

START_CASH = 1000.0
FEE_RATE = 0.001            # 0.1% of the money traded, on every buy and every sale
SHARES = 5
BUY_DAY = 2
SELL_DAY = 5


def read_price(text, day):
    try:
        price = float(text)
    except (TypeError, ValueError):
        price = math.nan
    if not (math.isfinite(price) and price > 0):
        sys.exit(f"Bad price on {day}")
    return price


def plan(day_number):
    """Shares to trade: positive buys, negative sells.

    It sees only the day number, so it cannot use a price from the future.
    """
    return {BUY_DAY: SHARES, SELL_DAY: -SHARES}.get(day_number, 0)


def main():
    cash, shares, yesterday = START_CASH, 0, None
    with open("lab_prices.csv", encoding="utf-8-sig", newline="") as file:
        for day_number, row in enumerate(csv.DictReader(file), start=1):
            open_price = read_price(row["open"], row["date"])
            close = read_price(row["close"], row["date"])

            trade = plan(day_number)
            traded = trade * open_price         # negative for a sale, so cash goes up
            fee = abs(traded) * FEE_RATE
            cash -= traded + fee
            shares += trade
            equity = cash + shares * close

            returns = "NA NA"
            if yesterday is not None:
                growth = close / yesterday
                returns = f"{100 * (growth - 1):.2f} {100 * math.log(growth):.2f}"
            print(f"{row['date']} {trade} {shares} {fee:.2f} {cash:.2f} {equity:.2f} {returns}")
            yesterday = close


if __name__ == "__main__":
    main()
