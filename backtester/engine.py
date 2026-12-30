"""Daily backtester: many stocks, one account.

A decision made after one day's close trades at the next day's open. `run` takes
prices and target weights and returns everything that happened, in order.
See week2_lab/DESIGN.md for the rules and the reasons behind them.
"""
import csv
import math
from dataclasses import dataclass

# Added before rounding down, so 11.9999999999 (really 12) doesn't become 11.
ROUNDING = 1e-10


class InputError(ValueError):
    """The input files can't be trusted, so there is no result."""


@dataclass(frozen=True)
class Fill:
    date: str
    ticker: str
    shares: int             # negative for a sale
    price: float
    fee: float


@dataclass(frozen=True)
class Settle:
    """A delisted holding turned into cash at its last close."""
    date: str
    ticker: str
    shares: int
    price: float


@dataclass(frozen=True)
class Day:
    date: str
    cash: float
    equity: float


@dataclass(frozen=True)
class Bar:
    open: float
    close: float
    volume: float


# --- reading the files -------------------------------------------------------

def read_table(path, columns):
    """Read a CSV into {date: {ticker: row}}. Row order never matters after this."""
    table = {}
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        absent = set(columns) - set(reader.fieldnames or [])
        if absent:
            raise InputError(f"{path} has no column {', '.join(sorted(absent))}")
        for row in reader:
            day = table.setdefault(row["date"], {})
            if row["ticker"] in day:
                raise InputError(f"duplicate row in {path}: {row['date']} {row['ticker']}")
            day[row["ticker"]] = row
    return table


def number(row, column):
    try:
        value = float(row[column])
    except (TypeError, ValueError):
        value = math.nan
    if not math.isfinite(value):
        raise InputError(f"bad {column} on {row['date']} for {row['ticker']}")
    return value


def read_prices(path):
    table = read_table(path, ["date", "ticker", "open", "high", "low", "close", "volume"])
    if not table:
        raise InputError(f"no rows in {path}")
    prices = {}
    for day, rows in table.items():
        prices[day] = {}
        for ticker, row in rows.items():
            open_, high, low, close, volume = (
                number(row, c) for c in ("open", "high", "low", "close", "volume"))
            if not (0 < low <= min(open_, close) and max(open_, close) <= high) or volume < 0:
                raise InputError(f"bad price on {day} for {ticker}")
            prices[day][ticker] = Bar(open_, close, volume)
    return prices


def read_weights(path):
    table = read_table(path, ["date", "ticker", "target_weight"])
    return {day: {ticker: number(row, "target_weight") for ticker, row in rows.items()}
            for day, rows in table.items()}


def read_gaps(path):
    """Explained gaps: {(date, ticker): reason}.

    no_trade   the stock has no price that day, and we know why
    delisted   its first day without a price, for good
    """
    gaps = {}
    for day, rows in read_table(path, ["date", "ticker", "reason"]).items():
        for ticker, row in rows.items():
            if row["reason"] not in ("no_trade", "delisted"):
                raise InputError(f"unknown reason in {path}: {row['reason']}")
            gaps[day, ticker] = row["reason"]
    return gaps


# --- the engine --------------------------------------------------------------

def check_inputs(prices, weights, fee_rate, slippage, cash):
    if not (0 <= fee_rate < 1 and 0 <= slippage < 1):
        raise InputError("fee and slippage must be at least 0 and below 1")
    if not (math.isfinite(cash) and cash > 0):
        raise InputError("starting cash must be above 0")
    tickers = sorted({ticker for rows in prices.values() for ticker in rows})
    for day, targets in weights.items():
        if day not in prices:
            raise InputError(f"decision on {day}, which has no prices")
        if sorted(targets) != tickers:
            raise InputError(f"the decision on {day} must list every stock exactly once")
        if min(targets.values()) < 0:
            raise InputError(f"negative weight on {day}")
        if sum(targets.values()) > 1 + ROUNDING:
            raise InputError(f"weights on {day} add up to more than 1")
    return tickers


def run(prices, weights, fee_rate=0.001, slippage=0.0, cash=1000.0, gaps=None):
    """Replay every day, oldest first. Returns a list of Fill, Settle and Day."""
    gaps = gaps or {}
    tickers = check_inputs(prices, weights, fee_rate, slippage, cash)
    held = dict.fromkeys(tickers, 0)
    pending = {}            # target shares waiting for the next open
    last_close = {}         # the newest close known for each stock
    delisted = set()
    events = []

    for day in sorted(prices):
        bars = prices[day]

        # 0. Every missing price needs an explanation.
        for ticker in tickers:
            reason = gaps.get((day, ticker))
            if ticker in bars:
                if reason or ticker in delisted:
                    raise InputError(f"{ticker} has a price on {day} but is listed as a gap")
            elif reason == "delisted":
                delisted.add(ticker)
                pending.pop(ticker, None)
                if held[ticker]:
                    events.append(Settle(day, ticker, held[ticker], last_close[ticker]))
                    cash += held[ticker] * last_close[ticker]
                    held[ticker] = 0
            elif reason != "no_trade" and ticker not in delisted:
                raise InputError(f"no price on {day} for {ticker}, and no explanation")

        # 1. Open: trade towards the waiting targets. Sales first, to pay for the
        #    buys, then A-Z so that the result is the same on every run.
        tradable = [t for t in tickers if t in pending and t in bars and bars[t].volume > 0]
        for side in (-1, 1):
            for ticker in tradable:
                shares = pending[ticker] - held[ticker]
                if shares * side <= 0:
                    continue
                price = bars[ticker].open * (1 + side * slippage)
                if side > 0:
                    affordable = math.floor(cash / (price * (1 + fee_rate)) + ROUNDING)
                    shares = min(shares, affordable)
                    if shares == 0:
                        continue
                fee = abs(shares) * price * fee_rate
                cash -= shares * price + fee
                held[ticker] += shares
                if cash < -1e-6 or held[ticker] < 0:
                    raise AssertionError(f"impossible account on {day}: {cash=} {held[ticker]=}")
                cash = max(cash, 0.0)       # clears a rounding error, never a real debt
                events.append(Fill(day, ticker, shares, price, fee))
        # An order that had its chance is finished, even if cash cut it short.
        # One for a stock that couldn't trade today keeps waiting.
        for ticker in tradable:
            del pending[ticker]

        # 2. Close: value the whole account once, before any target is worked out.
        for ticker, bar in bars.items():
            last_close[ticker] = bar.close
        equity = cash + sum(held[t] * last_close[t] for t in tickers if held[t])
        events.append(Day(day, cash, equity))

        # 3. After the close: tonight's weights become target shares for the next open.
        if day in weights:
            pending = {}
            for ticker, weight in weights[day].items():
                if weight > 0 and (ticker in delisted or ticker not in last_close):
                    raise InputError(f"weight on {day} for {ticker}, which is not listed")
                pending[ticker] = (
                    math.floor(equity * weight / last_close[ticker] + ROUNDING) if weight else 0)
    return events


def to_text(event):
    if isinstance(event, Fill):
        return (f"FILL {event.date} {event.ticker} {event.shares} "
                f"{event.price:.4f} {event.fee:.4f}")
    if isinstance(event, Settle):
        return f"SETTLE {event.date} {event.ticker} {event.shares} {event.price:.4f}"
    return f"DAY {event.date} {event.cash:.4f} {event.equity:.4f}"
