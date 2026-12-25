"""Split and bonus adjustment.

On the ex-date the share count rises by `factor` and the price falls by it.
Prices before the ex-date are divided by the factor, volumes multiplied.
Dividends and demergers are NOT adjusted; demergers are listed so they get flagged.
"""
import json
import re

import numpy as np
import pandas as pd

from download import ACTIONS_DIR

RUPEES = r"R[se]\.?\s*(\d+(?:\.\d+)?)"
FACE_VALUE = re.compile(rf"(?:split|sub-?division|consolidation).*?from\s*{RUPEES}.*?to\s*{RUPEES}", re.I)
# Digits must follow "Bonus" directly, so "Bonus NCRPS 4:1" (preference shares) is not a match.
BONUS = re.compile(r"bonus[\s-]*(\d+)\s*:\s*(\d+)", re.I)
SHOULD_PARSE = re.compile(r"split|sub-?division|consolidation|bonus", re.I)
NOT_EQUITY = re.compile(r"bonus\s*(ncrps|debenture|preference)", re.I)
DEMERGER = re.compile(r"demerger|spin.?off", re.I)

ACTION_COLUMNS = ["ex_date", "issuer", "symbol", "kind", "factor", "subject"]


def parse_subject(subject):
    """Turn NSE's free text into [(kind, factor), ...]."""
    found = []
    for old, new in FACE_VALUE.findall(subject):
        found.append(("split", float(old) / float(new)))         # 10 -> 2 gives 5
    for a, b in BONUS.findall(subject):
        found.append(("bonus", (int(a) + int(b)) / int(b)))      # a new for every b held
    if DEMERGER.search(subject):
        found.append(("demerger", 1.0))
    if not found and SHOULD_PARSE.search(subject) and not NOT_EQUITY.search(subject):
        found.append(("unparsed", 1.0))                          # flagged by the checks
    return found


def load_actions(issuers):
    """Every split, bonus and demerger for these companies, from the raw JSON."""
    rows = []
    for path in sorted(ACTIONS_DIR.glob("*.json")):
        for r in json.loads(path.read_text()):
            isin = r["isin"] or ""
            if isin[:7] not in issuers or isin[7:9] != "01":
                continue
            for kind, factor in parse_subject(r["subject"]):
                rows.append((pd.to_datetime(r["exDate"], format="%d-%b-%Y"),
                             isin[:7], r["symbol"], kind, factor, r["subject"].strip()))
    # NSE sometimes lists one event twice; the same kind, day and factor is one event.
    return (pd.DataFrame(rows, columns=ACTION_COLUMNS)
            .drop_duplicates(["ex_date", "issuer", "kind", "factor"])
            .sort_values(["ex_date", "issuer", "kind"], ignore_index=True))


def adjust(raw, actions):
    """Add adjusted columns next to raw_* ones.

    Events with an ex-date after the last price are ignored: they haven't happened yet.
    """
    df = raw.sort_values(["issuer", "date"], ignore_index=True)
    factor = np.ones(len(df))
    due = actions[(actions["factor"] != 1) & (actions["ex_date"] <= df["date"].max())]
    for event in due.itertuples():
        before = (df["issuer"] == event.issuer) & (df["date"] < event.ex_date)
        factor[before.to_numpy()] *= event.factor
    df["factor"] = factor
    for col in ("open", "high", "low", "close"):
        df[col] = df[f"raw_{col}"] / df["factor"]
    df["volume"] = (df["raw_volume"] * df["factor"]).round().astype("int64")
    return df
