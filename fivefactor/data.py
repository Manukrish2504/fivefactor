"""Load the committed CSV snapshots into one daily table, free of look-ahead.

Every column in the returned frame is knowable at the NSE close of that row's date.
Series that are published after the NSE close (USD/INR, Brent, Wikipedia pageviews)
are shifted by one day before being aligned.
"""

from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
FEAR_PAGES = ["Stock_market_crash", "Recession", "Bear_market", "Financial_crisis"]


def _read(name: str) -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / f"{name}.csv", index_col="date", parse_dates=True)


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
    """ETF closing prices, with the day's open/high/low shape taken from the NIFTY 50.

    Yahoo's NIFTYBEES open/high/low are full of freak prints: the average overnight
    gap is 1.1% against 0.4% for the index it tracks, and 83 lows sit 3%+ below the
    index's low. Left in, they trigger stops that no real order would have hit. The
    closes track the index well, so we keep each ETF close and rebuild that day's
    open/high/low from the index's own open/high/low relative to its close.
    """
    both = etf.join(index.add_suffix("_idx"), how="inner").dropna(subset=["close", "close_idx"])
    out = pd.DataFrame(index=both.index)
    for col in ("open", "high", "low"):
        out[col] = both["close"] * both[f"{col}_idx"] / both["close_idx"]
    out["close"] = both["close"]
    return out


def load_market() -> pd.DataFrame:
    """Daily NIFTYBEES bars plus the raw inputs each factor needs."""
    etf = repair_split_glitches(_read("niftybees"))
    etf = etf[etf["volume"] > 0]  # drop non-trading placeholder rows
    out = clean_bars(etf, _read("nifty"))

    out["vix"] = _aligned(_read("indiavix")["close"], out.index, lag_days=0)
    out["usdinr"] = _aligned(_read("usdinr")["close"], out.index, lag_days=1)
    out["brent"] = _aligned(_read("brent")["close"], out.index, lag_days=1)

    # Wikipedia: smooth on calendar days (people read on weekends too), then lag two
    # days: a day's count is published some hours after UTC midnight with no guaranteed
    # time, so at the NSE close of day D only views up to D-2 are safely known.
    fear = _read("wiki_pageviews")[FEAR_PAGES].sum(axis=1)
    out["fear_views_7d"] = _aligned(fear.rolling(7).mean(), out.index, lag_days=2)
    out["fear_views_90d"] = _aligned(fear.rolling(90).median(), out.index, lag_days=2)
    return out
