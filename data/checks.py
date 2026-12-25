"""Sanity checks. Each returns flags (date, ticker, check, note) and changes nothing."""
import pandas as pd

FLAG_COLUMNS = ["date", "ticker", "check", "note"]
BIG_MOVE = 0.20
MARKET = "*"                        # a flag about the whole market, not one stock


def flags(rows, check, note):
    """`note` is fixed text, or a function of the row."""
    return pd.DataFrame(
        [(r.date, r.ticker, check, note(r) if callable(note) else note)
         for r in rows.itertuples()], columns=FLAG_COLUMNS)


def positive(df):
    prices = [c for c in df if c.removeprefix("raw_") in ("open", "high", "low", "close")]
    bad = ~(df[prices] > 0).all(axis=1) | ~(df["volume"] >= 0)      # NaN counts as bad
    return flags(df[bad], "bad_price_or_volume", "FIX THE PARSER; row kept")


def ohlc_order(df):
    bad = ((df["low"] > df[["open", "close"]].min(axis=1))
           | (df["high"] < df[["open", "close"]].max(axis=1)))
    return flags(df[bad], "ohlc_order", "low <= open, close <= high fails; row kept")


def duplicates(df):
    return flags(df[df.duplicated(["date", "ticker"], keep=False)], "duplicate_row",
                 "more than one row for this date and ticker; FIND OUT WHY")


def trading_days(df):
    """Weekend sessions, and weekdays when the market has no data at all."""
    days = pd.DatetimeIndex(df["date"].unique()).sort_values()
    weekend = pd.DataFrame({"date": days[days.day_of_week >= 5], "ticker": MARKET})
    absent = pd.bdate_range(days[0], days[-1]).difference(days)
    return pd.concat([
        flags(weekend, "not_a_weekday", "NSE published a bhavcopy: special session; rows kept"),
        flags(pd.DataFrame({"date": absent, "ticker": MARKET}), "weekday_without_session",
              "NSE has no bhavcopy (404): taken as a holiday; nothing filled"),
    ])


def gaps(df, other_series):
    """Runs of missing days per stock, one flag for each run."""
    days = pd.DatetimeIndex(df["date"].unique()).sort_values()
    elsewhere = other_series.groupby("ticker")
    out = []
    for ticker, rows in df.groupby("ticker"):
        absent = days.difference(rows["date"])
        if absent.empty:
            continue
        moved = (elsewhere.get_group(ticker).set_index("date")["series"]
                 if ticker in elsewhere.groups else pd.Series(dtype=str))
        position = pd.Series(days.get_indexer(absent), index=absent)
        for _, run in position.groupby((position.diff() != 1).cumsum()):
            first, last = run.index[0], run.index[-1]
            series = sorted(set(moved.reindex(run.index).dropna()))
            if series:
                why = f"traded in series {'/'.join(series)}, not EQ"
            elif last == days[-1]:
                why = "no trades to the end of the data: delisted, merged or suspended"
            elif first == days[0]:
                why = "not listed yet"
            else:
                why = "no trades: suspended or illiquid"
            out.append((first, ticker, "missing_days",
                        f"{len(run)} session(s) to {last:%Y-%m-%d}; {why}; not filled"))
    return pd.DataFrame(out, columns=FLAG_COLUMNS)


def big_moves(df, actions):
    df = df.sort_values(["ticker", "date"])
    previous = df.groupby("ticker")
    df = df.assign(move=previous["close"].pct_change(fill_method=None),
                   raw_move=previous["raw_close"].pct_change(fill_method=None),
                   previous=previous["date"].shift())
    days = pd.DatetimeIndex(df["date"].unique()).sort_values()
    events = {}
    for a in actions.itertuples():
        events.setdefault(a.issuer, []).append(a)

    def during(r):                  # events since this stock's previous row
        return [a for a in events.get(r.issuer, []) if r.previous < a.ex_date <= r.date]

    def note(r):
        since = ("" if days.get_loc(r.date) - days.get_loc(r.previous) == 1
                 else f" since {r.previous:%Y-%m-%d}, across a gap")
        text = f"adjusted close moved {r.move:+.1%}{since}; "
        found = during(r)
        if found:
            return text + "; ".join(f"{a.kind}, factor {a.factor:g}" for a in found) + "; row kept"
        return text + "no split, bonus or demerger found: treated as a real move; row kept"

    unexplained = flags(df[df["move"].abs() > BIG_MOVE], "move_beyond_20pct", note)
    # Adjustment worked: the raw price jumped and the adjusted one didn't.
    solved = df[(df["raw_move"].abs() > BIG_MOVE) & (df["move"].abs() <= BIG_MOVE)]
    fixed = flags(solved, "raw_move_beyond_20pct", lambda r: (
        f"raw {r.raw_move:+.1%}, adjusted {r.move:+.1%}; "
        + "; ".join(f"{a.kind}, factor {a.factor:g} applied" for a in during(r))))
    return pd.concat([unexplained, fixed])


def action_notes(df, actions):
    """Demergers (left unadjusted) and action text the parser couldn't read."""
    names = df.drop_duplicates("issuer", keep="last").set_index("issuer")["ticker"]
    a = actions[actions["ex_date"].between(df["date"].min(), df["date"].max())]
    a = a.assign(date=a["ex_date"], ticker=a["issuer"].map(names))
    return pd.concat([
        flags(a[a["kind"] == "demerger"], "demerger", "not adjusted: neither a split nor a bonus"),
        flags(a[a["kind"] == "unparsed"], "unparsed_action",
              lambda r: f"FIX THE PARSER: {r.subject}"),
    ])


def row_count(df):
    expected = df["ticker"].nunique() * df["date"].nunique()
    note = (f"{len(df)} rows; {df['ticker'].nunique()} stocks x {df['date'].nunique()} sessions "
            f"= {expected}; {len(df) / expected:.1%} present, see missing_days")
    return pd.DataFrame([(df["date"].max(), MARKET, "row_count", note)], columns=FLAG_COLUMNS)


def run_all(df, actions, other_series):
    found = [positive(df), ohlc_order(df), duplicates(df), trading_days(df),
             gaps(df, other_series), big_moves(df, actions), action_notes(df, actions),
             row_count(df)]
    found = [f for f in found if not f.empty]
    return pd.concat(found).sort_values(["date", "ticker", "check"], ignore_index=True)
