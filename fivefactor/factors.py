"""The five factors. Each maps the market table to a score in [-1, +1] per day.

+1 means "this factor says own the index", -1 means "this factor says don't".
Every score for day D uses only information available at the NSE close of day D
(see data.py for how late-published series are lagged).

The scaling constants (what counts as a "full" score) are judgement calls fixed
before any backtest was run; they were not optimised.
"""

import numpy as np
import pandas as pd

from fivefactor.config import FACTORS

YEAR = 252  # trading days


def _clip(s: pd.Series) -> pd.Series:
    return s.clip(-1.0, 1.0)


def trend(m: pd.DataFrame) -> pd.Series:
    """Is the long-term direction up? Distance of price from its 200-day average.

    Why: markets under-react to slow news, so direction persists (Faber 2007;
    Moskowitz, Ooi & Pedersen 2012). 10% above the average counts as a full +1.
    Weakness: late at V-shaped bottoms, whipsaws in sideways markets.
    """
    sma200 = m["close"].rolling(200).mean()
    return _clip((m["close"] / sma200 - 1) / 0.10)


def pullback(m: pd.DataFrame) -> pd.Series:
    """Has price dipped hard in the last few days? 2-day RSI, inverted.

    Why: index-level returns have shown short-term reversal since the 2000s
    (Baltussen, van Bekkum & Da 2019) - sharp dips tend to bounce as liquidity returns.
    RSI(2) of 0 scores +1 (oversold), 100 scores -1 (overbought).
    Weakness: on its own it buys into crashes; the trend factor has to hold it back.
    """
    change = m["close"].diff()
    gain = change.clip(lower=0).ewm(alpha=1 / 2, adjust=False).mean()
    loss = (-change.clip(upper=0)).ewm(alpha=1 / 2, adjust=False).mean()
    rsi = 100 * gain / (gain + loss).replace(0, np.nan)
    return _clip((50 - rsi.fillna(50)) / 50)


def calm(m: pd.DataFrame) -> pd.Series:
    """Is the market calm? Where India VIX sits within its own last year.

    Why: volatility clusters, so a high-VIX day is followed by more rough days.
    This is a risk factor, not a return forecast: high VIX does not reliably predict
    falls (RBI research finds the opposite at 1-3 months). It keeps us small when
    the ride is rough. Lowest VIX of the year scores +1, highest scores -1.
    """
    rank = m["vix"].rolling(YEAR).rank(pct=True)
    return _clip(1 - 2 * rank)


def macro(m: pd.DataFrame) -> pd.Series:
    """Are India's two big external pressures easing? Rupee and crude oil, 20-day moves.

    Why: India imports ~85% of its oil, so rising Brent hurts margins and the current
    account (Driesprong et al. 2008 for oil -> equities); a falling rupee goes with
    foreign investors pulling money out. Each 20-day change is scaled by its own
    one-year volatility; a 2-sigma adverse move in both scores -1.
    Weakness: the published effects are monthly, and rupee/equity causality runs both ways.
    """

    def z20(col: str) -> pd.Series:
        r = np.log(m[col]).diff()
        return r.rolling(20).sum() / (r.rolling(YEAR).std() * np.sqrt(20))

    return _clip(-(z20("usdinr") + z20("brent")) / 2 / 2)


def attention(m: pd.DataFrame) -> pd.Series:
    """OUR OWN FACTOR. Are people suddenly reading about crashes on Wikipedia?

    Input: combined daily pageviews of four English Wikipedia articles
    (Stock market crash, Recession, Bear market, Financial crisis).
    Signal: log of (last 7 days' average views / median of the last 90 days), so the
    long decline in Wikipedia traffic cancels out. Scaled by its one-year volatility.

    Sign, fixed before testing: a surge in fear-reading scores NEGATIVE. Moat et al.
    (2013, Scientific Reports) found rising views of financial pages came before
    falls in the Dow. Weakness: that was weekly US data; English Wikipedia is global,
    not Indian; and Challet & Ayed (2013) showed such results can be keyword luck.
    """
    surge = np.log(m["fear_views_7d"] / m["fear_views_90d"])
    return _clip(-surge / (2 * surge.rolling(YEAR).std()))


def insider(m: pd.DataFrame) -> pd.Series:
    """A SIXTH CANDIDATE, TESTED AND LEFT OUT. Are company insiders buying more than usual?

    Input: NSE's public register of insider trades. Each day, of the companies whose
    promoters, directors or key managers traded in the open market over the last 90 days,
    the share that were buying. Signal: that share minus its own one-year median, scaled
    by its one-year volatility. Sign, fixed before testing: more buying than usual scores
    POSITIVE (Seyhun 1988; Lakonishok & Lee 2001: insiders in aggregate buy before rises).

    Why it is not one of the five: swapped in for each factor in turn on the design
    period, it lowered the Sharpe ratio every time (see the report). The register also
    starts in late 2015 and stops in April 2026, so it cannot be tested on the final
    test and has no opinion today.
    """
    half = YEAR // 2
    gap = m["insider_buy_share"] - m["insider_buy_share"].rolling(YEAR, min_periods=half).median()
    return _clip(gap / (2 * gap.rolling(YEAR, min_periods=half).std()))


# Short descriptions shown in the UI and the report.
FACTOR_INFO = {
    "trend": {
        "title": "Trend",
        "question": "Is the long-term direction up?",
        "input": "NIFTYBEES close vs its 200-day average",
        "why": "Markets under-react to slow news, so direction persists.",
        "source": "Faber 2007; Moskowitz, Ooi & Pedersen 2012",
    },
    "pullback": {
        "title": "Pullback",
        "question": "Has price dipped sharply in the last few days?",
        "input": "2-day RSI, inverted",
        "why": "Sharp index dips tend to bounce as liquidity returns.",
        "source": "Baltussen, van Bekkum & Da 2019",
    },
    "calm": {
        "title": "Calm",
        "question": "Is the market calm or stressed?",
        "input": "India VIX rank within its last 252 days",
        "why": "Volatility clusters: rough days follow rough days. A risk gauge, not a forecast.",
        "source": "Moreira & Muir 2017; RBI working paper on India VIX",
    },
    "macro": {
        "title": "Macro pressure",
        "question": "Are the rupee and crude oil easing or squeezing India?",
        "input": "20-day moves in USD/INR and Brent, volatility-scaled",
        "why": "India imports ~85% of its oil; a weak rupee goes with foreign outflows.",
        "source": "Driesprong, Jacobsen & Maat 2008",
    },
    "attention": {
        "title": "Crash attention (our own)",
        "question": "Are people suddenly reading about crashes on Wikipedia?",
        "input": "Pageviews of 4 crash/recession articles: last 7 days vs 90-day median",
        "why": "A surge in fear-reading has preceded falls; retail worry shows up in "
        "what people look up before it shows up in prices.",
        "source": "Idea from Moat et al. 2013 (Scientific Reports); built by us from "
        "the Wikimedia pageviews API",
    },
}

_FUNCTIONS = {
    "trend": trend,
    "pullback": pullback,
    "calm": calm,
    "macro": macro,
    "attention": attention,
}


def compute_factors(market: pd.DataFrame) -> pd.DataFrame:
    """All five scores, one column per factor, one row per trading day.

    A factor with too little history yet scores 0 (no opinion) rather than blocking
    the other four.
    """
    return pd.DataFrame({name: _FUNCTIONS[name](market) for name in FACTORS}).fillna(0.0)


def atr(market: pd.DataFrame, days: int) -> pd.Series:
    """Average true range: the typical daily price swing, used to size stops."""
    prev_close = market["close"].shift(1)
    true_range = pd.concat(
        [
            market["high"] - market["low"],
            (market["high"] - prev_close).abs(),
            (market["low"] - prev_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    return true_range.rolling(days).mean()
