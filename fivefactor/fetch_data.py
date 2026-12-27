"""One-off downloader. Writes the CSV snapshots in data/ that everything else reads.

Run: uv run python -m fivefactor.fetch_data
The snapshots are committed so the backtest is reproducible offline and cannot
silently change when a vendor revises history.
"""

import time
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
START, END = "2015-07-01", "2026-12-25"

TICKERS = {
    "niftybees": "NIFTYBEES.NS",  # the traded product
    "nifty": "^NSEI",
    "indiavix": "^INDIAVIX",
    "usdinr": "INR=X",
    "brent": "BZ=F",
    "spx": "^GSPC",
}
# Wikipedia articles whose readership proxies retail fear / attention.
WIKI_PAGES = ["Stock_market_crash", "Recession", "Bear_market", "NIFTY_50", "Financial_crisis"]
WIKI_URL = (
    "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
    "en.wikipedia/all-access/user/{page}/daily/{start}/{end}"
)


def fetch_prices(start: str = START, end: str = END, folder: Path = DATA_DIR) -> None:
    for name, ticker in TICKERS.items():
        df = yf.download(ticker, start=start, end=end, auto_adjust=False, progress=False)
        df.columns = [c[0].lower().replace(" ", "_") for c in df.columns]
        df.index.name = "date"
        df.to_csv(folder / f"{name}.csv", float_format="%.4f")
        print(f"{name}: {len(df)} rows {df.index.min().date()} -> {df.index.max().date()}")


def fetch_wiki() -> None:
    cols = {}
    for page in WIKI_PAGES:
        url = WIKI_URL.format(page=page, start=START.replace("-", ""), end=END.replace("-", ""))
        for attempt in range(5):  # Wikimedia throttles bursts; back off and retry
            r = requests.get(url, headers={"User-Agent": "fivefactor-research/0.1"}, timeout=60)
            if r.status_code != 429:
                break
            time.sleep(5 * (attempt + 1))
        r.raise_for_status()
        time.sleep(2)
        items = r.json()["items"]
        cols[page] = pd.Series(
            [i["views"] for i in items],
            index=pd.to_datetime([i["timestamp"][:8] for i in items]),
        )
    df = pd.DataFrame(cols)
    df.index.name = "date"
    df.to_csv(DATA_DIR / "wiki_pageviews.csv")
    print(f"wiki: {len(df)} rows {df.index.min().date()} -> {df.index.max().date()}")


# NSE's public register of insider-trading disclosures (SEBI rules of 2015). It starts in
# late 2015, so there is nothing for the older final-test years.
INSIDER_URL = "https://www.nseindia.com/api/corporates-pit"
# The people who run or control a company. Employees are left out: their trades are
# mostly sales of shares granted as pay, which say little about the business.
SENIOR = {"Promoters", "Promoter Group", "Director", "Key Managerial Personnel"}


def fetch_insider(start: str = "2015-10-01", end: str = END) -> None:
    """Per day a disclosure became public: how many companies had a senior insider
    buying in the open market, and how many had one selling."""
    rows = []
    for q in pd.period_range(start, end, freq="Q"):
        params = {
            "index": "equities",
            "from_date": q.start_time.strftime("%d-%m-%Y"),
            "to_date": q.end_time.strftime("%d-%m-%Y"),
        }
        r = requests.get(
            INSIDER_URL,
            params=params,
            headers={"User-Agent": "fivefactor-research/0.1"},
            timeout=120,
        )
        r.raise_for_status()
        found = r.json().get("data") or []
        rows += [
            (t["date"], t["symbol"], t["acqMode"])
            for t in found
            if t["personCategory"] in SENIOR
            and t["acqMode"] in ("Market Purchase", "Market Sale")
            and str(t["secType"]).lower().startswith("equity")
        ]
        print(f"insider {q}: {len(found)} disclosures")
        time.sleep(2)  # one request a quarter, gently
    df = pd.DataFrame(rows, columns=["date", "symbol", "mode"])
    df["date"] = pd.to_datetime(df["date"], format="%d-%b-%Y %H:%M").dt.normalize()
    daily = df.drop_duplicates().groupby(["date", "mode"])["symbol"].nunique().unstack(fill_value=0)
    daily = daily.rename(columns={"Market Purchase": "buyers", "Market Sale": "sellers"})
    daily.columns.name = None
    daily.to_csv(DATA_DIR / "insider_trades.csv")
    print(f"insider: {len(daily)} days {daily.index.min().date()} -> {daily.index.max().date()}")


if __name__ == "__main__":
    DATA_DIR.mkdir(exist_ok=True)
    fetch_prices()
    fetch_wiki()
    fetch_insider()
    # Older data for the final test (see data.load_market). Only the index, VIX, rupee
    # and Brent files are used from it; there are no Wikipedia pageviews that far back.
    (DATA_DIR / "early").mkdir(exist_ok=True)
    fetch_prices("2007-01-01", START, DATA_DIR / "early")
