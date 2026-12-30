# Week 2, Guide 01: multi-stock backtester

- **Owner:** Pavitra Kalola | **Validator:** [a different teammate]
- **Setup:** Python 3.10 or newer. Nothing to install, except for the real-data run, which needs
  `pip install -r requirements.txt` from the repo root
- **Data:** `prices.csv` is the guide's two made-up stocks. `real_data.py` uses `data/clean/`, built from NSE
  files ([how](../../data/README.md))
- **Design:** see [DESIGN.md](./DESIGN.md) | **Checks:** see [VALIDATION.md](./VALIDATION.md)

## Run it

In this folder. The last two numbers are the fee rate and the slippage.

    python ../replay.py prices.csv weights.csv 0.001 0

The last line should be `DAY 2026-01-12 1063.9300 1063.9300`. To check everything:

    python verify.py python ../replay.py

It should print 13 PASS lines, then `All checks passed.` (`python verify.py` alone looks for the lab's reference
engine, which isn't in this repo.)

## Files

**In.** `prices.csv`: `date,ticker,open,high,low,close,volume`. `weights.csv`: `date,ticker,target_weight`, where
0.4 means 40% of the account. A date with a decision lists every stock once. Row order doesn't matter.

**Out.**

    FILL date ticker shares price fee     shares below 0 is a sale
    DAY  date cash equity                 at the close

**Make weights.** `strategy` follows Contract 1:

    python strategy --data prices.csv --out myhold.csv
    python strategy --data prices.csv --out mycross.csv --mode cross

## Results

Starting cash ₹1,000. The full ledgers are in [`outputs/`](./outputs), named by fee and slippage.

| Run | Decisions | Fee | Slippage | Final equity | Return |
|---|---|---|---|---|---|
| Manual | `weights.csv` | 0.1% | 0 | 1063.9300 | +6.39% |
| Buy and hold | `hold.csv` | 0.1% | 0 | 1007.2000 | +0.72% |
| Crossover | `cross.csv` | 0.1% | 0 | 930.8490 | −6.92% |
| Stress | `weights.csv` | 0.1% | 0.2% | 1059.7901 | +5.98% |

Six days check the arithmetic. They say nothing about whether a strategy is any good.

## Our own 60 stocks

From the repo root: `python backtester/real_data.py`. What it does and why its result is not evidence about
the strategies is in [DESIGN.md](./DESIGN.md#moving-to-our-60-stocks).
