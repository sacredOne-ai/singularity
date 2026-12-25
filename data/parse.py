"""Read raw bhavcopies, in either NSE format, into one schema."""
import pandas as pd

from download import raw_files

# our name -> header before 8 July 2024, header since (UDiFF)
HEADERS = {
    "date":   ("TIMESTAMP", "TradDt"),
    "symbol": ("SYMBOL", "TckrSymb"),
    "series": ("SERIES", "SctySrs"),
    "isin":   ("ISIN", "ISIN"),
    "open":   ("OPEN", "OpnPric"),
    "high":   ("HIGH", "HghPric"),
    "low":    ("LOW", "LwPric"),
    "close":  ("CLOSE", "ClsPric"),
    "volume": ("TOTTRDQTY", "TtlTradgVol"),
    "value":  ("TOTTRDVAL", "TtlTrfVal"),
}
OLD = {old: name for name, (old, _) in HEADERS.items()}
NEW = {new: name for name, (_, new) in HEADERS.items()}


def read_bhavcopy(path, expected_date=None):
    """All ordinary shares in one file, every series.

    An Indian ISIN reads INE + 4-character issuer + 2-digit security type + ...;
    type 01 is ordinary equity. That drops ETFs (INF...), bonds and warrants.
    `issuer` (the first 7 characters) stays the same through renames and splits,
    so it identifies the company; the symbol and the full ISIN do not.
    """
    df = pd.read_csv(path, compression="zip", skipinitialspace=True)
    new = "TckrSymb" in df.columns
    names = NEW if new else OLD
    df = df[list(names)].rename(columns=names)

    # The format is spelled out so 03-04 can never be read the wrong way round.
    df["date"] = pd.to_datetime(df["date"].str.title(),
                                format="%Y-%m-%d" if new else "%d-%b-%Y")
    if expected_date and set(df["date"].dt.date) != {expected_date}:
        raise ValueError(f"{path.name} holds data for {set(df['date'].dt.date)}")

    for col in ("symbol", "series", "isin"):
        df[col] = df[col].astype("string").str.strip()
    equity = df["isin"].str.startswith("INE") & (df["isin"].str[7:9] == "01")
    df = df[equity.fillna(False)].copy()
    df["issuer"] = df["isin"].str[:7]
    df[["open", "high", "low", "close"]] = df[["open", "high", "low", "close"]].astype("float64")
    df["volume"] = df["volume"].astype("int64")
    return df


def parse_days(issuers=None, dates=None):
    """Stack the raw files. `issuers` keeps those companies, `dates` those days."""
    frames = []
    for d, path in raw_files().items():
        if dates is not None and d not in dates:
            continue
        df = read_bhavcopy(path, d)
        frames.append(df if issuers is None else df[df["issuer"].isin(issuers)])
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
