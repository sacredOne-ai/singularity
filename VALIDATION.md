# Validation log

- [Week 1, Guide 01: five-day replay](./backtester/week1_lab/own_data/VALIDATION.md)
- [Week 1, Guide 02: order book](./exchange/week1_lab/VALIDATION.md)
- [Week 2, Guide 01: multi-stock backtester](./backtester/week2_lab/VALIDATION.md)
- Data pipeline: below

## Data pipeline

Owner: Pavitra Kalola | Validator: [name] | Date: [date] | Commit: [ID]

### Owner's checks, 25 December 2026

These are not the validation. The validator repeats or replaces them below.

| Check | Result |
|---|---|
| Unit tests (`python -m pytest`) | 24 pass |
| Download | 1,240 bhavcopies, 0 failed days |
| Section 9 checks | All run; every flag is in `data/clean/flags.csv`. No bad prices, wrong high/low or duplicate rows |
| Moves beyond 20% | 9 explained by a split or bonus and gone after adjustment; 13 remain, each with a note |
| Trading days | Every NIFTY 50 session is present. Six more of ours are weekend sessions with an NSE file |
| Renames | All 4 match NSE's own list |
| Daily update | Adding the last 40 sessions with `update` gives the same files as a full rebuild |
| Second source | 71,271 closes compared with Yahoo for 58 stocks: 470 differ by more than 1% |

The 470 differences:

| Rows | Cause |
|---|---|
| 388 | RELIANCE before 20 July 2023: Yahoo adjusts for that day's demerger, we don't. Constant 8.34% |
| 57 | Yahoo repeats the previous day's close: 47 on 18 March 2025, 7 on 15 January 2024, 3 others |
| 19 | IIFL, INVENTURE and M&MFIN just before a rights issue, which Yahoo adjusts for and we don't |
| 6 | Not explained: ARVIND 2022-10-24; ETERNAL 2025-04-11 and 2025-04-15; 3MINDIA, DWARKESH and SFL 2025-05-02 |

### Validator's checks

Work from `data/README.md` alone. Write the expected value before looking at ours.

| Test | Expected (worked out before running) | Got | Pass/Fail |
|---|---|---|---|
| Rebuild from a clean clone with `build` | | | |
| Adjust one split by hand. Suggested: NAUKRI, face value Rs 10 to Rs 2, ex-date 7 May 2025; raw close on 6 May 2025 was 6984.50 | | | |
| Compare 20 random rows with a second source (`verify` prints 20; pick your own too) | | | |
| Look up the six unexplained rows on NSE | | | |

Problems found and how they were fixed:

Not checked yet:

Signed: [validator]
