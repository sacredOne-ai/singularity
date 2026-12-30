# Backtester design

**Owner:** Pavitra Kalola | **Validator:** [a different teammate]

## The path from data to equity

    prices.csv ──> strategy ──> weights.csv
        │                           │
        │        after the close    ▼
        ├──────────────────> target shares ──> order = target − held
        │                                          │
        │        next open                         ▼
        ├──────────────────────────────────────> fill ──> cash, shares, fee
        │        that close                                   │
        └───────────────────────────────────────────────> equity

A decision made after one close can trade at the next trading day's open, never earlier.

## What the engine remembers between days

| | Set when | Known then |
|---|---|---|
| Cash | At each fill | Today's open |
| Shares held of each stock | At each fill | Today's open |
| Target shares waiting to trade | After the close | Today's close and everything before it |
| Last close of each stock | At the close | Today's close |

## Sizing and rounding

    equity = cash + sum of (shares held × today's close)
    target = floor(equity × weight ÷ today's close)
    order  = target − held

- Equity is worked out once, for the whole account, before any target. So no stock's target depends on another's.
- Whole shares only, rounded down. 1e−10 is added first, so 11.9999999999 counts as 12.
- **When cash runs short,** a buy is cut to `floor(cash ÷ (price × (1 + fee rate)))`. The part not bought is dropped.
  The engine doesn't try again until there is a new decision.

## Costs

- Buy price is `open × (1 + slippage)`; sell price is `open × (1 − slippage)`.
- The fee is `shares × that price × fee rate`, on every buy and every sale. 0.1% stands in for brokerage, taxes and
  exchange charges together.
- **Order on one day:** all sales first, so their cash can pay for the buys. Then A-Z within each side, so every run
  gives the same result. A-Z favours stocks early in the alphabet when cash runs short. We kept it because it is
  simple and matches the reference engine.

## Edge cases

| Case | What happens |
|---|---|
| Weight 0 | Sell all of it at the next open |
| No decision that evening | Keep what we hold |
| Decision on the last day | Never fills. No final sale is invented; equity is that day's close |
| Duplicate row, bad price, high below low, negative volume | The run stops with an error |
| Decision that skips a stock, has a negative weight, or adds up to more than 1 | The run stops with an error |
| Missing price | The run stops, unless the gap is on the explained list (below) |

## Moving to our 60 stocks

Our NSE data has gaps, so `replay.py --gaps gaps.csv` takes a list of explained ones: `date,ticker,reason`.

| Situation | Rule |
|---|---|
| Not listed yet | On the list as `no_trade`. It must have weight 0 until its first close |
| A row is missing | If it isn't on the list, the run stops |
| Suspended, in another series, or no volume | It doesn't trade. Its order waits for the first day it can, unless a newer decision replaces it. Valued at its last close, never a later one |
| Split or bonus | Prices in `data/clean` are already adjusted, volume too. The engine adjusts nothing |
| Dividend | Not in the prices, and not paid into cash. Returns are understated for stocks that pay them |
| Demerger | Not adjusted, and the new company's shares are not added. This shows as a loss that a real holder didn't have |
| Delisted | The holding becomes cash at its last close, with no fee, and prints a `SETTLE` line |

**Where our gaps come from.** Most are days NSE moved a stock out of the EQ series, taken from
`data/clean/other_series.csv`. The rest were looked up in the raw NSE files and are written in `real_data.py`: HDFC and
PEL stop trading, and EMBDL has no row on 12 days in April and May 2026, when it traded only one day a week.

**Settling at the last close is an assumption.** Holders of HDFC and PEL received shares in another company. We
have not looked up those terms.

**Look-ahead.** The strategy sees closes up to the decision day only, separately for each stock. After a gap its averages start
again. A test cuts off the future at many points and checks that nothing earlier changes.

**Survivorship.** The stocks were picked by traded value over the first 60 sessions, to 23 March 2022, not from today's index.
There is no random seed. The list and the method are in `data/reference/universe.csv` and `data/README.md`. Because
the choice used those 60 sessions, `real_data.py` starts after them.

**The real-data run** gave the following on 28 December 2026, from 24 March 2022 to 24 December 2026, with ₹1 crore, a
0.1% fee and no slippage:

| Strategy | Final equity | Fills | Fees |
|---|---|---|---|
| Buy and hold | ₹1,78,29,697 (+78.3%) | 60 | ₹8,002 |
| Crossover, 20 and 50 days | ₹1,48,79,688 (+48.8%) | 21,331 | ₹3,25,794 |

It shows the engine copes with real gaps. It is not evidence about the strategies: demergers and dividends are wrong as
described above, only one setting was tried, and there is no benchmark yet.

The crossover trades a lot because with 60 stocks the set to hold changes almost every day, and each new decision
resizes every holding.

## Changes from the guide

- Files are checked before the first line is printed, so an error never leaves half a ledger. A missing price is found
  during the run, but nothing is printed then either.
- The engine also stops on a high below the low, or a negative volume.
- The explained-gaps list, waiting orders and `SETTLE` are ours. Without `--gaps`, the output is the same as the reference.
- The benchmark allows at most 20% in one stock. Neither the engine nor `strategy` enforces that yet; the
  strategies stay under it with four or more stocks, because each gets 80% ÷ number of stocks.
