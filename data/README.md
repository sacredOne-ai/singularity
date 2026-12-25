# data

Daily NSE prices for 60 stocks from 27 December 2021, adjusted for splits and bonuses.
One row per stock per trading day:

    date, ticker, open, high, low, close, volume

## Run it

From the repo root, with Python 3.12 or newer:

    python -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt

    python data/pipeline.py build      # rebuild everything from NSE; about 40 minutes the first time
    python data/pipeline.py update     # add the newest days; run after NSE publishes in the evening
    python data/pipeline.py export     # write data/clean/prices.csv from the stored table
    python data/pipeline.py verify     # compare with Yahoo Finance
    python -m pytest

`build` can be stopped and restarted: it never fetches a file it already has. If any day fails
to download it stops before changing the dataset, and lists the days in `data/raw/_failed.txt`.
`update` works in a fresh clone, because it starts from the committed table.

## Sources

| What | Where | Why |
|---|---|---|
| Prices | NSE daily bhavcopy (`nsearchives.nseindia.com`) | The official record. Unadjusted, so we do the adjustment ourselves. |
| Splits, bonuses, demergers | NSE corporate actions (`www.nseindia.com`, which now redirects to `www.nseindia.in`) | The official ratio and ex-date. |
| Renames | NSE `symbolchange.csv` | Cross-check on `symbol_map.csv`. |
| Second source | Yahoo Finance through `yfinance` | Independent check only. No Yahoo price enters the table. |

The download date is `built_on` in `clean/build_info.json`.

## Files

| File | Contents |
|---|---|
| `raw/` | Downloads exactly as received. Not in git. |
| `reference/universe.csv` | The 60 companies and how each ranked. |
| `clean/prices.parquet` | The table: adjusted prices, `raw_*` prices, and the factor between them. |
| `clean/prices.csv` | Contract 1 export. Not in git; run `export`. |
| `clean/actions.csv` | Every split, bonus and demerger found, with NSE's wording. |
| `clean/symbol_map.csv` | Every symbol and ISIN each company has used, with dates. |
| `clean/other_series.csv` | Days a stock traded outside the EQ series. Explains gaps. |
| `clean/flags.csv` | Sanity-check log: date, ticker, check, what was done. |
| `clean/second_source.csv` | Closes more than 1% away from Yahoo's. |

Code: `download.py`, `parse.py`, `universe.py`, `adjust.py`, `checks.py`, `second_source.py`,
run by `pipeline.py`. Settings are in `config.py`.

## Decisions

**Universe.** All NSE ordinary shares that traded on each of the first 60 sessions, ranked by
median daily traded value over those sessions. Twenty evenly spaced ranks from each of 1-100
(large), 101-250 (mid) and 251-500 (small). These bands are by traded value, not market cap.
Nothing after March 2022 affects the choice, so companies that later fell or delisted are included.
Start backtests after those 60 sessions: before then, the choice itself uses the future.

**Identity.** A company is the first seven characters of its ISIN (country and issuer). That
survives renames and the new ISIN issued after a split. `ticker` is the latest symbol, for all dates.

**Adjustment.** Before an ex-date, prices are divided by the factor and volume is multiplied by it.
Split Rs 10 to Rs 2: 5. Bonus a:b: (a + b) / b. Several events multiply. Announced events whose
ex-date is after the last price are left out until they happen.

**Not adjusted: dividends and demergers.** A demerger shows as a real-looking overnight fall. Each
one is flagged as `demerger`; a strategy should not trade on that day's return.

**EQ series only.** When NSE moves a stock to another series, such as BE, those days are missing.

**Gaps are never filled**, and checks never change data.

## Known problems

Figures are for the build of 25 December 2026: 60 stocks, 1,240 sessions to 24 December 2026, 72,949 rows.

- **Two stocks end early.** HDFC from 13 July 2023 and PEL from 23 September 2025. They are kept on purpose.
- **Six demergers are not adjusted:** PEL, RELIANCE, STAR, QUESS, VEDL and TRIVENI. Dates are in
  `actions.csv`. For STAR, QUESS and TRIVENI the fall appears about ten sessions after the ex-date,
  when the stock returned to the EQ series.
- **Rights issues are not adjusted.** IIFL, INVENTURE and M&MFIN each had one. The effect is about 3-4%.
- **Long gaps outside the EQ series:** INVENTURE and HSCL in 2024, EMBDL in 2025-26. The first return after a
  gap covers the whole gap, not one day.
- **POLICYBZR fell 36% on 24 September 2026.** NSE lists no split, bonus or demerger, and Yahoo has
  the same close, so it is kept as a real move. We have not looked up the reason.
- **No earlier-year holiday calendar.** NSE's page covers only the current year. A weekday with no bhavcopy (404) is
  taken as a holiday, and cross-checked against the dates the NIFTY 50 index traded.
- **Yahoo disagrees by more than 1% on 470 of 71,271 closes.** Six are unexplained; see
  [VALIDATION.md](../VALIDATION.md).
