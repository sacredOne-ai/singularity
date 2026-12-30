# Validation log

Validator: [name, not the owner] | Date: [date] | Commit: [ID]

Language and version: Python [`python --version`] | Run command: `python verify.py python ../replay.py`, in this folder

## Validator's checks

Write your prediction BEFORE you run each case.

| Case | My prediction | What the engine printed | Pass/Fail |
|------|---------------|-------------------------|-----------|
| Six days by hand (worksheet.csv) | | | |
| tests/base, hold, cross | | | |
| tests/free, stress | | | |
| tests/shuffle | | | |
| tests/cap | | | |
| tests/future | | | |
| tests/duplicate, missing, overweight | | | |
| Changed close, unchanged past (verify.py) | | | |
| Our own test (tests/my_test) | | | |
| One trade from the real-data run, by hand | | | |

Problems found, the fix commit, and the rerun:

Not checked yet:

Signed: [validator]

## Owner's own testing, 28 December 2026

Kept apart from the validator's. It doesn't replace any row above.

| Check | Result |
|---|---|
| `verify.py` | All 13 pass |
| `python -m pytest backtester/tests/test_week2_engine.py` | All pass |
| Against the lab's `reference/replay.py`, 400 random markets | Same output every time |
| Buy and hold on the real data, worked out without the engine | Same final equity |
| Five bugs planted in copies of the engine | All caught |

`tests/my_test` buys both stocks, sells everything, then makes no decision for three days. Its expected output was
worked out by hand before the first run:

    6 Jan  buy 5 A at 102, fee 0.510              cash 1000 − 510.510 = 489.490
           B wants 10; floor(489.490 ÷ 49.049) = 9, fee 0.441   cash 489.490 − 441.441 = 48.049
    7 Jan  sell 5 A at 108, fee 0.540             cash 48.049 + 539.460 = 587.509
           sell 9 B at 50, fee 0.450              cash 587.509 + 449.550 = 1037.059
    8-12   nothing held, no decision              cash stays 1037.059
