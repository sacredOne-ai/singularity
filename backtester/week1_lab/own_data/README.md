# Five-day account replay

- **Owner:** Pavitra Kalola | **Validator:** [a different teammate]
- **Input:** `lab_prices.csv`: RELIANCE, 3, 4, 5, 6 and 7 January 2022. Raw (unadjusted) open and
  close from the NSE daily bhavcopies, written by `make_prices.py`. No split or bonus that week.
- **Run:** Rust 1.70 or newer. In this folder: `rustc run.rs -o demo`, then `./demo > actual.txt`
- **Rule:** buy 10 shares at the open on day 2, sell all 10 at the open on day 4
- **Starting cash:** ₹30,000 | **Fee:** 0.1% of each buy and each sale
- **Output:** date, trade, shares, fee, cash, equity, simple %, log %
- **Stops with a message if:** there are not exactly five different dates, oldest first; a price is
  not a positive number; or a trade would take cash below zero
- **Limits:** one stock, five days, fills at the open, no slippage
- **Checks:** see [VALIDATION.md](./VALIDATION.md)

The rule and the week were fixed before looking at the prices.

## What happened

1. The stock's biggest daily move was +2.26% on 4 January 2022, from a close of ₹2,403.85 to ₹2,458.10.
2. The account's biggest daily change was +₹397.84, also on 4 January: 10 shares bought at ₹2,415.90
   closed at ₹2,458.10, a gain of ₹422.00, less the ₹24.16 fee.
3. Fees cost ₹48.67 in total: ₹24.16 on the buy and ₹24.51 on the sale.

Final equity is ₹30,304.33, a gain of ₹304.33. Five days check the arithmetic. They say nothing
about whether the rule makes money.
