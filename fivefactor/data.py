"""Load the committed CSV snapshots into one daily table, free of look-ahead.

Every column in the returned frame is knowable at the NSE close of that row's date,
and each day's open is knowable at that day's open.
Series that are published after the NSE close (USD/INR, Brent, Wikipedia pageviews)
are shifted by one day before being aligned.
"""

from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
FEAR_PAGES = ["Stock_market_crash", "Recession", "Bear_market", "Financial_crisis"]


def _read(name: str, folder: Path = DATA_DIR) -> pd.DataFrame:
    return pd.read_csv(folder / f"{name}.csv", index_col="date", parse_dates=True)


def repair_split_glitches(px: pd.DataFrame) -> pd.DataFrame:
    """Undo bars that Yahoo left on the wrong side of a 10:1 split.

    NIFTYBEES split 10:1 on 2019-12-19; Yahoo's history has two bars at 1/10th the
    price. A one-day move beyond -80% followed by a recovery is a data error, not a
    market move (NSE circuit breakers halt the index at 20%), so rescale those bars.
    """
    px = px.copy()
    ratio = px["close"] / px["close"].shift(1)
    scale = pd.Series(1.0, index=px.index)
    in_glitch = False
    for day, r in ratio.items():
        if r < 0.2:
            in_glitch = True
        elif r > 5:
            in_glitch = False
        if in_glitch:
            scale[day] = 10.0
    for col in ("open", "high", "low", "close", "adj_close"):
        px[col] = px[col] * scale
    px["volume"] = px["volume"] / scale
    return px


def _aligned(series: pd.Series, index: pd.DatetimeIndex, lag_days: int) -> pd.Series:
    """Forward-fill `series` onto `index`, delayed by `lag_days` calendar days."""
    daily = series.asfreq("D").ffill().shift(lag_days)
    return daily.reindex(index, method="ffill")


def clean_bars(etf: pd.DataFrame, index: pd.DataFrame) -> pd.DataFrame:
    """ETF closing prices, with each day's open/high/low rebuilt from the NIFTY 50's moves.

    Yahoo's NIFTYBEES open/high/low are full of freak prints: the average overnight
    gap is 1.1% against 0.4% for the index it tracks, and 83 lows sit 3%+ below the
    index's low. Left in, they trigger stops that no real order would have hit. The
    closes track the index well, so we keep every ETF close and rebuild the rest:

        open[D] = ETF close[D-1] x (index open[D] / index close[D-1])   (same for high, low)

    Only yesterday's ETF close is used, so the open price contains nothing from later
    in day D. High and low are widened to contain the real close when the ETF's
    premium to the index moved during the day.
    """
    both = etf.join(index.add_suffix("_idx"), how="inner").dropna(subset=["close", "close_idx"])
    prev_ratio = (both["close"] / both["close_idx"]).shift(1)
    out = pd.DataFrame({col: both[f"{col}_idx"] * prev_ratio for col in ("open", "high", "low")})
    out["close"] = both["close"]
    out["high"] = out[["open", "high", "close"]].max(axis=1)
    out["low"] = out[["open", "low", "close"]].min(axis=1)
    return out.dropna()


def load_market(early: bool = False) -> pd.DataFrame:
    """Daily bars for the traded product plus the raw inputs each factor needs.

    Default: NIFTYBEES from July 2015. With `early=True`: September 2007 to June 2015,
    where the NIFTY 50 index itself stands in for the ETF (Yahoo's ETF history is too
    patchy that far back) and there are no Wikipedia pageviews (the API starts in
    July 2015), so the attention factor has no opinion.
    """
    if early:
        folder = DATA_DIR / "early"
        index = _read("nifty", folder)
        out = clean_bars(index, index)
    else:
        folder = DATA_DIR
        etf = repair_split_glitches(_read("niftybees"))
        etf = etf[etf["volume"] > 0]  # drop non-trading placeholder rows
        out = clean_bars(etf, _read("nifty"))

    out["vix"] = _aligned(_read("indiavix", folder)["close"], out.index, lag_days=0)
    out["usdinr"] = _aligned(_read("usdinr", folder)["close"], out.index, lag_days=1)
    out["brent"] = _aligned(_read("brent", folder)["close"], out.index, lag_days=1)
    if early:
        out["fear_views_7d"] = out["fear_views_90d"] = out["insider_buy_share"] = float("nan")
        return out

    # Wikipedia: smooth on calendar days (people read on weekends too), then lag two
    # days: a day's count is published some hours after UTC midnight with no guaranteed
    # time, so at the NSE close of day D only views up to D-2 are safely known.
    fear = _read("wiki_pageviews")[FEAR_PAGES].sum(axis=1)
    out["fear_views_7d"] = _aligned(fear.rolling(7).mean(), out.index, lag_days=2)
    out["fear_views_90d"] = _aligned(fear.rolling(90).median(), out.index, lag_days=2)

    # Insider disclosures (a candidate factor, see factors.insider). Of the companies whose
    # senior insiders traded in the last 90 days, the share that were buying. 90 days spans
    # a full results season, when insiders are barred from trading. Filings can be published
    # in the evening, so lag a day. The register stops in April 2026: no value after that.
    filed = _read("insider_trades").asfreq("D").fillna(0)
    sums = filed.rolling(90).sum()
    share = _aligned(sums["buyers"] / (sums["buyers"] + sums["sellers"]), out.index, lag_days=1)
    out["insider_buy_share"] = share.where(out.index <= filed.index.max() + pd.Timedelta(days=1))
    return out
