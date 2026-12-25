# Validation log

Validator: [name] | Date: [date] | Commit: [ID]

Command: `rustc run.rs -o demo && ./demo > actual.txt && diff actual.txt expected.txt`, in `../practice`

Change one thing at a time, then undo it with `git restore .` in that folder.
Expected values are from section 7 of the guide. Work each one out yourself before running.

| Test | What I changed | Expected (worked out before running) | Got | Pass/Fail |
|------|----------------|--------------------------------------|-----|-----------|
| 0 | Nothing | Matches expected.txt | | |
| A | Fee rate to 0 (`FEE_RATE` in `run.rs`) | Final equity 1040.00 | | |
| B | All prices to 100 | Final equity 999.00 | | |
| C | Last open 110 to 90 | Days 1-4 unchanged; final equity 939.04 | | |
| D | Day 3 close to 0 | Stops: "Bad price on 2026-01-07" | | |
| E | Day 2 copied twice | Practice program: 993.99, no warning (known bug) | | |
| E, fixed | Day 2 copied twice in `own_data/lab_prices.csv` | Our program stops: "Repeated date 2022-01-04" | | |
| Formula | Nothing; `own_data`, on a calculator | 30000 + 10 × (2451.20 − 2415.90) − 0.001 × 10 × (2415.90 + 2451.20) = 30304.33 | | |

Problems found and how they were fixed:

- Bug E: the practice loop counts rows, so a repeated date sells a day early. Fixed in
  `own_data/run.rs`, which checks all dates before trading. The practice copy keeps the bug for test E.

Not checked yet:

Signed: [validator]
