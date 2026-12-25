"""Tests A-E from Week 1, Guide 01, section 7, done the way the validator does them:
change one thing in a copy of the program or the prices, then run it."""
import subprocess
import sys
from pathlib import Path

import pytest

LAB = Path(__file__).resolve().parents[1] / "week1_lab"


def read(name):
    return (LAB / name).read_text(encoding="utf-8")


def swap(text, old, new):
    """Replace text that must be there, so a test can't pass by changing nothing."""
    assert text.count(old) == 1, old
    return text.replace(old, new)


PRICES = read("practice/lab_prices.csv")
EXPECTED = read("practice/expected.txt")
PRACTICE = read("practice/run.py")
OWN = read("own_data/run.py")
# Our program following the practice plan, to run tests A-E on it too.
OWN_ON_PRACTICE = swap(swap(swap(OWN, "START_CASH = 30000.0", "START_CASH = 1000.0"),
                            "SHARES = 10", "SHARES = 5"), "SELL_DAY = 4", "SELL_DAY = 5")

both = pytest.mark.parametrize("program", [PRACTICE, OWN_ON_PRACTICE], ids=["practice", "own"])


@pytest.fixture
def run(tmp_path):
    def go(program, prices):
        (tmp_path / "run.py").write_text(program, encoding="utf-8")
        (tmp_path / "lab_prices.csv").write_text(prices, encoding="utf-8")
        return subprocess.run([sys.executable, "run.py"], cwd=tmp_path,
                              capture_output=True, text=True)
    return go


def output(result):
    assert result.returncode == 0, result.stderr
    return result.stdout


def error(result):
    assert result.returncode != 0
    return result.stderr.strip()


def final_equity(text):
    return text.splitlines()[-1].split(" ")[5]


@both
def test_unchanged_matches_expected(run, program):
    assert output(run(program, PRICES)) == EXPECTED


@both
def test_a_no_fee(run, program):
    program = swap(program, "FEE_RATE = 0.001", "FEE_RATE = 0")
    assert final_equity(output(run(program, PRICES))) == "1040.00"


@both
def test_b_flat_prices_cost_only_the_fees(run, program):
    header, *rows = PRICES.splitlines()
    flat = "\n".join([header, *(f"{row[:10]},100,100" for row in rows)]) + "\n"
    assert final_equity(output(run(program, flat))) == "999.00"


@both
def test_c_a_future_price_never_changes_the_past(run, program):
    out = output(run(program, swap(PRICES, "2026-01-09,110,", "2026-01-09,90,")))
    assert final_equity(out) == "939.04"
    assert out.splitlines()[:4] == EXPECTED.splitlines()[:4]


@both
def test_d_zero_price_stops_the_program(run, program):
    result = run(program, swap(PRICES, "2026-01-07,109,99", "2026-01-07,109,0"))
    assert error(result) == "Bad price on 2026-01-07"


def test_e_repeated_day(run):
    day2 = "2026-01-06,102,110\n"
    prices = swap(PRICES, day2, day2 * 2)
    # The practice program has the bug the guide describes; ours must refuse.
    assert final_equity(output(run(PRACTICE, prices))) == "993.99"
    result = run(OWN_ON_PRACTICE, prices)
    assert error(result) == "Repeated date 2026-01-06"
    assert result.stdout == ""


@pytest.mark.parametrize("old, new, message", [
    ("2026-01-09,110,108.90\n", "", "Expected 5 dates, found 4"),
    ("2026-01-05", "2026-01-08", "Dates out of order: 2026-01-06 after 2026-01-08"),
    ("2026-01-05", "05-01-2026", 'Bad date "05-01-2026"'),
    ("2026-01-05", "2026-1-5", 'Bad date "2026-1-5"'),
    ("102,110", "abc,110", "Bad price on 2026-01-06"),
])
def test_own_program_refuses_bad_files(run, old, new, message):
    assert message in error(run(OWN_ON_PRACTICE, swap(PRICES, old, new)))


def test_own_program_refuses_to_overspend(run):
    poor = swap(OWN_ON_PRACTICE, "START_CASH = 1000.0", "START_CASH = 510.0")
    assert error(run(poor, PRICES)) == "Not enough cash on 2026-01-06: short by 0.51"


def test_own_output_is_current_and_matches_the_formula(run):
    prices = read("own_data/lab_prices.csv")
    out = output(run(OWN, prices))
    assert out == read("own_data/actual.txt")
    opens = [float(row.split(",")[1]) for row in prices.splitlines()[1:]]
    cash, n, buy, sell = 30000, 10, opens[1], opens[3]
    assert final_equity(out) == f"{cash + n * (sell - buy) - 0.001 * n * (buy + sell):.2f}"
