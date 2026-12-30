# backtester

Written in Python, like the data pipeline and research it works with.

| | |
|---|---|
| [`engine.py`](./engine.py) | The daily backtester: many stocks, one account |
| [`replay.py`](./replay.py) | Runs it on two files and prints the ledger |
| [`real_data.py`](./real_data.py) | Runs two strategies on our own 60 stocks |
| [`week2_lab/`](./week2_lab) | Week 2, Guide 01 hand-in: strategies, worksheet, design, tests and validation log |
| [`week1_lab/`](./week1_lab) | Week 1, Guide 01: the five-day loop, on practice prices and on five real days |

`python -m pytest backtester/tests`, from the repo root, runs all the checks.
