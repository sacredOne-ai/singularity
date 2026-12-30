"""Week 2, Guide 01: the lab's checks, the worksheet, and the rules for untidy data."""
import csv
import random
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

import engine
import real_data
from engine import Bar, Day, Fill, InputError, Settle

BACKTESTER = Path(__file__).resolve().parents[1]
LAB = BACKTESTER / "week2_lab"


def lab_run(weights, fee=0.001, slippage=0.0):
    return engine.run(engine.read_prices(LAB / "prices.csv"),
                      engine.read_weights(LAB / weights), fee, slippage)


def decide(prices, out, *options):
    subprocess.run([sys.executable, LAB / "strategy", "--data", prices, "--out", out, *options],
                   check=True)
    return out.read_text()


def flat(*closes):
    """Bars that open where they close, or None for a day without a price."""
    return [c and Bar(c, c, 100) for c in closes]


def market(**stocks):
    """{'d1': {'A': Bar}, ...} from A=[Bar, None, ...]."""
    length = len(next(iter(stocks.values())))
    return {f"d{i + 1}": {t: bars[i] for t, bars in stocks.items() if bars[i]}
            for i in range(length)}


def of(kind, events):
    return [e for e in events if isinstance(e, kind)]


# --- the lab -----------------------------------------------------------------

def test_lab_checker_passes():
    done = subprocess.run([sys.executable, "verify.py", sys.executable, "../replay.py"],
                          cwd=LAB, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.stdout.count("PASS") == 13


@pytest.mark.parametrize("name", ["duplicate", "missing", "overweight"])
def test_bad_input_stops_for_the_right_reason(name):
    folder = LAB / "tests" / name
    done = subprocess.run([sys.executable, BACKTESTER / "replay.py", folder / "prices.csv",
                           folder / "weights.csv"], capture_output=True, text=True)
    reason = {"duplicate": "duplicate row", "missing": "no price on 2026-01-06 for B",
              "overweight": "add up to more than 1"}[name]
    assert done.returncode != 0 and done.stdout == ""
    assert done.stderr.startswith("Error: ") and reason in done.stderr


def test_worksheet_agrees_with_the_engine():
    events = lab_run("weights.csv")
    weights = engine.read_weights(LAB / "weights.csv")
    prices = engine.read_prices(LAB / "prices.csv")
    held = {"A": 0, "B": 0}
    with open(LAB / "worksheet.csv", newline="") as file:
        rows = list(csv.DictReader(file))
    assert [r["date"] for r in rows] == sorted(prices)
    for row, day in zip(rows, of(Day, events)):
        fills = [f for f in of(Fill, events) if f.date == row["date"]]
        for f in fills:
            held[f.ticker] += f.shares
        assert (int(row["shares_A"]), int(row["shares_B"])) == (held["A"], held["B"])
        assert float(row["cash"]) == pytest.approx(day.cash, abs=5e-4)
        assert float(row["fees_today"]) == pytest.approx(sum(f.fee for f in fills), abs=5e-4)
        assert float(row["equity"]) == pytest.approx(day.equity, abs=5e-4)
        for t in held:
            order = "-"
            if row["date"] in weights:
                order = str(int(day.equity * weights[row["date"]][t]
                                / prices[row["date"]][t].close + 1e-10) - held[t])
            assert row[f"next_order_{t}"] == order


@pytest.mark.parametrize("mode", ["hold", "cross"])
def test_strategies_make_the_guides_decisions(tmp_path, mode):
    assert decide(LAB / "prices.csv", tmp_path / "w.csv", "--mode", mode) == \
        (LAB / f"{mode}.csv").read_text()


@pytest.mark.parametrize("name, weights, fee, slippage", [
    ("manual", "weights.csv", "0.001", "0"), ("hold", "hold.csv", "0.001", "0"),
    ("crossover", "cross.csv", "0.001", "0"), ("stress", "weights.csv", "0.001", "0.002")])
def test_saved_outputs_are_current(name, weights, fee, slippage):
    text = "".join(engine.to_text(e) + "\n" for e in lab_run(weights, float(fee), float(slippage)))
    assert text == (LAB / "outputs" / f"{name}_fee{fee}_slippage{slippage}.txt").read_text()


# --- things that must hold on any data ---------------------------------------

def random_market(seed, days=40, tickers="ABCDE"):
    rng = random.Random(seed)
    prices, weights = {}, {}
    last = {t: rng.uniform(5, 400) for t in tickers}
    for i in range(days):
        day = f"2026-{1 + i // 28:02}-{1 + i % 28:02}"
        prices[day] = {}
        for t in tickers:
            open_ = round(last[t] * rng.uniform(.9, 1.1), 2)
            last[t] = round(open_ * rng.uniform(.9, 1.1), 2)
            prices[day][t] = Bar(open_, last[t], 100)
        if rng.random() < .5:
            parts = [rng.random() * rng.choice([0, 1]) for _ in range(len(tickers) + 1)]
            weights[day] = {t: p / (sum(parts) or 1) for t, p in zip(tickers, parts)}
    return prices, weights


@pytest.mark.parametrize("seed", range(20))
def test_accounts_add_up_on_random_markets(seed):
    prices, weights = random_market(seed)
    events = engine.run(prices, weights, 0.001, 0.002)
    cash, held = 1000.0, dict.fromkeys("ABCDE", 0)
    for e in events:
        if isinstance(e, Fill):
            assert e.shares != 0
            side = 1 if e.shares > 0 else -1
            assert e.price == pytest.approx(prices[e.date][e.ticker].open * (1 + side * 0.002))
            assert e.fee == pytest.approx(abs(e.shares) * e.price * 0.001)
            cash -= e.shares * e.price + e.fee
            held[e.ticker] += e.shares
            assert cash > -1e-6 and held[e.ticker] >= 0
        else:
            assert e.cash == pytest.approx(cash, abs=1e-6)
            worth = sum(n * prices[e.date][t].close for t, n in held.items())
            assert e.equity == pytest.approx(cash + worth)
    assert events == engine.run(prices, weights, 0.001, 0.002)      # same every time


@pytest.mark.parametrize("seed", range(10))
def test_cutting_off_the_future_changes_nothing_before_it(seed):
    prices, weights = random_market(seed)
    everything = engine.run(prices, weights)
    for cut in sorted(prices)[::7]:
        past = engine.run({d: v for d, v in prices.items() if d <= cut},
                          {d: v for d, v in weights.items() if d <= cut})
        assert past == [e for e in everything if e.date <= cut]


# --- untidy data -------------------------------------------------------------

def test_unexplained_gap_stops_the_run():
    prices = market(A=flat(10, 10, 10), B=flat(10, None, 10))
    with pytest.raises(InputError, match="no price on d2 for B"):
        engine.run(prices, {})
    assert len(engine.run(prices, {}, gaps={("d2", "B"): "no_trade"})) == 3


def test_order_waits_while_the_stock_cannot_trade():
    prices = market(A=flat(10, 10, 10, 10), B=flat(10, None, None, 20))
    gaps = {("d2", "B"): "no_trade", ("d3", "B"): "no_trade"}
    events = engine.run(prices, {"d1": {"A": 0, "B": .5}}, 0, gaps=gaps)
    assert of(Fill, events) == [Fill("d4", "B", 50, 20, 0)]


def test_newer_decision_replaces_a_waiting_order():
    prices = market(A=flat(10, 10, 10, 10), B=flat(10, None, None, 20))
    gaps = {("d2", "B"): "no_trade", ("d3", "B"): "no_trade"}
    decisions = {"d1": {"A": 0, "B": .5}, "d2": {"A": 0, "B": 0}}
    assert of(Fill, engine.run(prices, decisions, 0, gaps=gaps)) == []


def test_holding_is_valued_at_its_last_close_during_a_gap():
    prices = market(A=flat(10, 10, 10, 10), B=flat(10, 12, None, 99))
    events = engine.run(prices, {"d1": {"A": 0, "B": .5}}, 0, gaps={("d3", "B"): "no_trade"})
    # 50 shares bought at 12; d3 still uses 12 and knows nothing of 99.
    assert [d.equity for d in of(Day, events)] == [1000, 1000, 1000, 400 + 50 * 99]


def test_no_volume_means_no_trade():
    prices = market(A=[Bar(10, 10, 5), Bar(11, 11, 0), Bar(12, 12, 5)])
    events = engine.run(prices, {"d1": {"A": .5}}, 0)
    assert of(Fill, events) == [Fill("d3", "A", 50, 12, 0)]


def test_delisted_holding_becomes_cash_at_its_last_close():
    prices = market(A=flat(10, 10, 10, 10), B=flat(10, 12, None, None))
    gaps = {("d3", "B"): "delisted"}
    events = engine.run(prices, {"d1": {"A": 0, "B": .5}}, 0, gaps=gaps)
    assert of(Settle, events) == [Settle("d3", "B", 50, 12)]
    assert of(Day, events)[-1] == Day("d4", 1000, 1000)
    with pytest.raises(InputError, match="not listed"):
        engine.run(prices, {"d3": {"A": 0, "B": .5}}, 0, gaps=gaps)


def test_stock_not_listed_yet_cannot_be_given_a_weight():
    prices = market(A=flat(10, 10, 10), B=flat(None, 10, 10))
    gaps = {("d1", "B"): "no_trade"}
    with pytest.raises(InputError, match="not listed"):
        engine.run(prices, {"d1": {"A": 0, "B": .5}}, gaps=gaps)
    assert engine.run(prices, {"d1": {"A": .5, "B": 0}}, gaps=gaps)


@pytest.mark.parametrize("weights, message", [
    ({"d9": {"A": .1}}, "no prices"), ({"d1": {}}, "every stock"),
    ({"d1": {"A": .1, "Z": .1}}, "every stock"), ({"d1": {"A": -.1}}, "negative")])
def test_bad_decisions_are_refused(weights, message):
    with pytest.raises(InputError, match=message):
        engine.run(market(A=flat(10, 10)), weights)


@pytest.mark.parametrize("row", ["10,9,8,8.5,1", "0,1,0,1,1", "10,11,9,nan,1", "10,11,9,10,-1",
                                 "x,11,9,10,1"])
def test_bad_prices_are_refused(tmp_path, row):
    path = tmp_path / "p.csv"
    path.write_text(f"date,ticker,open,high,low,close,volume\n2026-01-05,A,{row}\n")
    with pytest.raises(InputError, match="bad"):
        engine.read_prices(path)


def test_crossover_needs_fresh_history_after_a_gap(tmp_path):
    rows = [("d1", "A", 1), ("d2", "A", 2), ("d3", "A", 3), ("d5", "A", 4), ("d6", "A", 5),
            ("d7", "A", 6)] + [(f"d{i}", "B", 1) for i in range(1, 8)]
    prices = tmp_path / "p.csv"
    prices.write_text("date,ticker,close\n" + "".join(f"{d},{t},{c}\n" for d, t, c in rows))
    chosen = [r for r in decide(prices, tmp_path / "w.csv", "--mode", "cross").splitlines()
              if ",A," in r]
    assert chosen == ["d3,A,0.4", "d4,A,0", "d7,A,0.4"]


def test_real_data_gaps_are_all_explained_or_left_for_the_engine_to_refuse():
    prices = pd.DataFrame([("2023-07-12", "HDFC"), ("2023-07-12", "X"), ("2023-07-13", "Y"),
                           ("2023-07-12", "Y"), ("2023-07-14", "Y")], columns=["date", "ticker"])
    other = pd.DataFrame([("2023-07-13", "X")], columns=["date", "ticker"])
    gaps = real_data.explain_gaps(prices, other)
    assert gaps.values.tolist() == [["2023-07-13", "HDFC", "delisted"],
                                    ["2023-07-13", "X", "no_trade"]]     # X on 14 July: unexplained
