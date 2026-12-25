import zipfile
from datetime import date

import pandas as pd
import pytest

import checks
import download
from adjust import ACTION_COLUMNS, adjust, parse_subject
from parse import read_bhavcopy
from second_source import compare

OLD_FILE = """SYMBOL,SERIES,OPEN,HIGH,LOW,CLOSE,LAST,PREVCLOSE,TOTTRDQTY,TOTTRDVAL,TIMESTAMP,TOTALTRADES,ISIN,
ABC,EQ,10,12,9,11,11,10,500,5500.5,03-APR-2023,3,INE123A01016,
ABC,N1,99,99,99,99,99,99,1,99,03-APR-2023,1,INE123A07016,
SOMEETF,EQ,50,50,50,50,50,50,1,50,03-APR-2023,1,INF123A01016,
"""
NEW_FILE = """TradDt,ISIN,TckrSymb,SctySrs,OpnPric,HghPric,LwPric,ClsPric,TtlTradgVol,TtlTrfVal
2024-10-01,INE123A01024,ABCNEW,EQ,10.00,12.00,9.00,11.00,500,5500.50
"""


def zipped(tmp_path, text):
    path = tmp_path / "day.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("day.csv", text)
    return path


def table(closes, start="2024-01-01", ticker="ABC", issuer="INE123A"):
    """A raw table in which every price of a day equals that day's close."""
    df = pd.DataFrame({"date": pd.bdate_range(start, periods=len(closes)),
                       "ticker": ticker, "issuer": issuer, "raw_volume": 100})
    for col in ("open", "high", "low", "close"):
        df[f"raw_{col}"] = [float(c) for c in closes]
    return df


def actions(*rows):
    df = pd.DataFrame([(pd.Timestamp(d), "INE123A", "ABC", kind, factor, "")
                       for d, kind, factor in rows], columns=ACTION_COLUMNS)
    return df.astype({"ex_date": "datetime64[ns]", "factor": float})


NO_OTHER = pd.DataFrame(columns=["date", "ticker", "series"])


# --- parsing -----------------------------------------------------------------

def test_both_formats_give_the_same_schema(tmp_path):
    old = read_bhavcopy(zipped(tmp_path, OLD_FILE), date(2023, 4, 3))    # 3 April, not 4 March
    new = read_bhavcopy(zipped(tmp_path, NEW_FILE), date(2024, 10, 1))
    assert sorted(old.columns) == sorted(new.columns)
    assert old["symbol"].tolist() == ["ABC"]             # the bond and the ETF are dropped
    assert old["volume"].tolist() == new["volume"].tolist() == [500]


def test_renamed_and_split_stock_keeps_its_issuer(tmp_path):
    old = read_bhavcopy(zipped(tmp_path, OLD_FILE))
    new = read_bhavcopy(zipped(tmp_path, NEW_FILE))
    assert old["issuer"].iloc[0] == new["issuer"].iloc[0]


def test_file_for_the_wrong_day_is_refused(tmp_path):
    with pytest.raises(ValueError):
        read_bhavcopy(zipped(tmp_path, OLD_FILE), date(2023, 3, 4))


@pytest.mark.parametrize("subject, expected", [
    ("Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 2/- Per Share", [("split", 5)]),
    ("Face Value Split (Sub-Division) - From Rs10/- Per Share To Re 1/- Per Share", [("split", 10)]),
    ("Consolidation Of Equity Shares From Re 1 Per Share To Rs 10 Per Share", [("split", 0.1)]),
    ("Bonus 1:1", [("bonus", 2)]),
    ("Bonus- 3:2", [("bonus", 2.5)]),
    ("Interim Dividend - Rs 5 Per Share/Bonus 1:2", [("bonus", 1.5)]),
    ("Bonus 1:1/Face Value Split (Sub-Division) - From Rs 10/- Per Share To Rs 5/- Per Share",
     [("split", 2), ("bonus", 2)]),
    ("Scheme Of Arrangement - Bonus Ncrps 4:1", []),
    ("Dividend - Rs 3 Per Share", []),
    ("Demerger", [("demerger", 1)]),
    ("Bonus Issue", [("unparsed", 1)]),
])
def test_subjects(subject, expected):
    assert parse_subject(subject) == expected


# --- adjustment --------------------------------------------------------------

def test_factors_multiply_and_start_on_the_ex_date():
    # split of 5 on 3 Jan, bonus 1:1 on 5 Jan
    out = adjust(table([1000, 1000, 200, 200, 100]),
                 actions(("2024-01-03", "split", 5), ("2024-01-05", "bonus", 2)))
    assert out["close"].tolist() == [100] * 5
    assert out["volume"].tolist() == [1000, 1000, 200, 200, 100]
    assert out["raw_close"].tolist() == [1000, 1000, 200, 200, 100]


def test_future_action_is_not_applied():
    out = adjust(table([100, 100]), actions(("2024-02-01", "split", 2)))
    assert out["close"].tolist() == [100, 100]


# --- checks: each must fire on bad data --------------------------------------

def test_row_checks():
    good = adjust(table([10, 10]), actions())
    assert checks.positive(good).empty and checks.ohlc_order(good).empty
    assert checks.duplicates(good).empty
    assert len(checks.positive(good.assign(close=0.0))) == 2
    assert len(checks.positive(good.assign(close=float("nan")))) == 2
    assert len(checks.ohlc_order(good.assign(low=11.0))) == 2
    assert len(checks.duplicates(pd.concat([good, good]))) == 4


def test_trading_days():
    df = adjust(table([10] * 5), actions())
    df = df[df["date"] != "2024-01-03"]
    df.loc[df["date"] == "2024-01-05", "date"] = pd.Timestamp("2024-01-06")     # a Saturday
    found = checks.trading_days(df).set_index("check")["date"]
    assert found["not_a_weekday"] == pd.Timestamp("2024-01-06")
    assert set(found["weekday_without_session"]) == {pd.Timestamp("2024-01-03"),
                                                     pd.Timestamp("2024-01-05")}


def test_gaps_are_grouped_and_explained():
    full = table([10] * 6, ticker="FULL", issuer="INE999A")
    holed = table([10] * 6).drop([1, 2, 5])
    other = pd.DataFrame({"date": pd.to_datetime(["2024-01-02", "2024-01-03"]),
                          "ticker": "ABC", "series": "BE"})
    found = checks.gaps(pd.concat([full, holed]), other)
    assert found["ticker"].tolist() == ["ABC", "ABC"]
    assert "2 session(s)" in found["note"][0] and "series BE" in found["note"][0]
    assert "delisted" in found["note"][1]


def test_big_moves_separate_real_ones_from_adjusted_ones():
    split = actions(("2024-01-02", "split", 5))
    fixed = checks.big_moves(adjust(table([1000, 200, 260]), split), split)
    assert fixed["check"].tolist() == ["move_beyond_20pct", "raw_move_beyond_20pct"]
    assert "real move" in fixed["note"].iloc[0]
    missed = checks.big_moves(adjust(table([1000, 200]), actions()), actions())
    assert missed["check"].tolist() == ["move_beyond_20pct"]


def test_big_move_across_a_gap_says_so():
    full = adjust(table([10] * 4, ticker="FULL", issuer="INE999A"), actions())
    holed = adjust(table([100, 100, 100, 60]).drop([1, 2]), actions())
    found = checks.big_moves(pd.concat([full, holed]), actions())
    assert found["ticker"].tolist() == ["ABC"]
    assert "since 2024-01-01, across a gap" in found["note"].iloc[0]


def test_second_source_reports_a_wrong_factor():
    ours = pd.DataFrame({"date": [1, 2], "ticker": "ABC", "close": [50.0, 100.0]})
    theirs = pd.DataFrame({"date": [1, 2], "ticker": "ABC", "yahoo_close": [100.0, 100.1]})
    both, wrong = compare(ours, theirs)
    assert len(both) == 2 and wrong["date"].tolist() == [1]


# --- download ----------------------------------------------------------------

def test_download_skips_retries_and_reports(tmp_path, monkeypatch):
    for name, value in {"RAW": tmp_path, "MISSING_FILE": tmp_path / "_missing.txt",
                        "FAILED_FILE": tmp_path / "_failed.txt", "PAUSE": 0}.items():
        monkeypatch.setattr(download, name, value)
    answers = {date(2024, 1, 1): "missing", date(2024, 1, 2): "ok", date(2024, 1, 3): "failed"}
    asked = []

    def fake_fetch(session, d):
        asked.append(d)
        return answers[d], b"data" if answers[d] == "ok" else None

    monkeypatch.setattr(download, "fetch", fake_fetch)
    span = (date(2024, 1, 1), date(2024, 1, 3))
    assert download.download_bhavcopies(*span) == ["2024-01-03"]
    assert download.download_bhavcopies(*span) == ["2024-01-03"]
    assert asked == [*answers, date(2024, 1, 3)]          # only the failure is asked again
    assert (tmp_path / "_failed.txt").read_text() == "2024-01-03\n"
