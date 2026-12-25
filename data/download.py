"""Download NSE files into data/raw/. Anything already there is not fetched again."""
import io
import json
import logging
import time
import zipfile
from datetime import date, datetime, timedelta

import requests

from config import MISSING_STATUSES, PAUSE, RAW, START, UA, UDIFF_FROM

log = logging.getLogger("download")
MISSING_FILE = RAW / "_missing.txt"
FAILED_FILE = RAW / "_failed.txt"
ACTIONS_DIR = RAW / "actions"
SYMBOL_CHANGES = RAW / "symbolchange.csv"

# www.nseindia.com currently redirects to www.nseindia.in; requests follows it.
ACTIONS_URL = ("https://www.nseindia.com/api/corporates-corporateActions"
               "?index=equities&from_date=01-01-{y}&to_date=31-12-{y}")
SYMBOL_CHANGES_URL = "https://nsearchives.nseindia.com/content/equities/symbolchange.csv"
GIVE_UP_AFTER = 5                   # failures in a row: we are blocked or offline


def new_session():
    session = requests.Session()
    session.headers.update(UA)
    return session


def url_for(d):
    if d >= UDIFF_FROM:
        return ("https://nsearchives.nseindia.com/content/cm/"
                f"BhavCopy_NSE_CM_0_0_0_{d:%Y%m%d}_F_0000.csv.zip")
    mon = d.strftime("%b").upper()
    return ("https://nsearchives.nseindia.com/content/historical/EQUITIES/"
            f"{d:%Y}/{mon}/cm{d:%d}{mon}{d:%Y}bhav.csv.zip")


def raw_path(d):
    return RAW / f"{d:%Y%m%d}.zip"


def raw_files():
    """{date: path} for every bhavcopy on disk, in date order."""
    return {datetime.strptime(p.stem, "%Y%m%d").date(): p
            for p in sorted(RAW.glob("[0-9]*.zip"))}


def save(path, content):
    """Write then rename, so an interrupted run never leaves half a file behind."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_bytes(content)
    tmp.replace(path)


def load_missing():
    return set(MISSING_FILE.read_text().split()) if MISSING_FILE.exists() else set()


def fetch(session, d):
    """Return ('ok', bytes), ('missing', None) or ('failed', None)."""
    for attempt in range(1, 4):
        try:
            r = session.get(url_for(d), timeout=30)
        except requests.RequestException as e:
            log.warning("%s attempt %d: %s", d, attempt, e)
            time.sleep(5 * attempt)
            continue
        if r.status_code in MISSING_STATUSES:
            return "missing", None
        if r.status_code == 429:                       # rate limited: back off
            log.warning("%s: 429, sleeping 60s", d)
            time.sleep(60)
            continue
        if r.status_code == 200 and zipfile.is_zipfile(io.BytesIO(r.content)):
            return "ok", r.content
        log.warning("%s attempt %d: status %s, not a zip", d, attempt, r.status_code)
        time.sleep(3 * attempt)
    return "failed", None


def download_bhavcopies(start=START, end=None):
    """Fetch every day from start to end. Returns the dates that failed.

    Weekends are tried too: NSE holds the odd Saturday or Sunday session.
    """
    end = end or date.today()
    RAW.mkdir(parents=True, exist_ok=True)
    missing = load_missing()
    session = new_session()
    counts = {"ok": 0, "missing": 0, "failed": 0}
    failed, in_a_row = [], 0

    for i in range((end - start).days + 1):
        d = start + timedelta(days=i)
        if raw_path(d).exists() or d.isoformat() in missing:
            continue
        status, content = fetch(session, d)
        counts[status] += 1
        in_a_row = in_a_row + 1 if status == "failed" else 0
        if status == "ok":
            save(raw_path(d), content)
        elif status == "missing":
            # Don't remember recent dates: the file may just not be published yet.
            if d < date.today() - timedelta(days=2):
                with MISSING_FILE.open("a") as f:
                    f.write(d.isoformat() + "\n")
        else:
            failed.append(d.isoformat())
            if in_a_row >= GIVE_UP_AFTER:
                log.error("%d failures in a row, stopping at %s", in_a_row, d)
                break
        time.sleep(PAUSE)

    FAILED_FILE.write_text("".join(f"{d}\n" for d in failed))
    log.info("bhavcopies: %s", counts)
    if failed:
        log.warning("failed dates (re-run to retry): %s", failed)
    return failed


def download_actions(start=START, end=None):
    """One JSON file of corporate actions per calendar year.

    A year is final only if it was fetched after the year ended.
    """
    end = end or date.today()
    session = new_session()
    for year in range(start.year, end.year + 1):
        path = ACTIONS_DIR / f"{year}.json"
        if path.exists() and date.fromtimestamp(path.stat().st_mtime).year > year:
            continue
        r = session.get(ACTIONS_URL.format(y=year), timeout=60)
        r.raise_for_status()
        rows = json.loads(r.content)
        if not isinstance(rows, list) or not rows:
            raise RuntimeError(f"corporate actions {year}: expected a list of rows")
        save(path, r.content)
        log.info("corporate actions %d: %d rows", year, len(rows))
        time.sleep(PAUSE)


def download_symbol_changes():
    """NSE's own list of renames, used to cross-check ours."""
    r = new_session().get(SYMBOL_CHANGES_URL, timeout=30)
    r.raise_for_status()
    save(SYMBOL_CHANGES, r.content)
