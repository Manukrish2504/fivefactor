# FiveFactor: design, limits and AI log

Dumroo Hackathon 2026, Problem 1. One product (NIFTYBEES ETF, NIFTY 50), one market (NSE cash),
long or flat, daily data from July 2015 to December 2026, paper money in Dumroo Coins (DC).

**Result in one line:** on unseen data the system returned +0.38% a year against +9.87% for buy
and hold. It did not work as a money-maker. This page says why we believe that number, and what
we learned.

## Design

Five factors each give a score from -1 (avoid) to +1 (own). The engine averages them with equal
weights. Flat: BUY when the score reaches +0.05. Long: SELL when it falls to -0.15. Every
decision carries a sentence naming the factors that drove it.

| Factor | Input | Why we chose it | Did it help? Sharpe lost when removed (dev / holdout) |
|---|---|---|---|
| Trend | Price vs 200-day average | Direction persists (Faber; Moskowitz et al.) | Dev yes (0.19). Holdout no (-0.27) |
| Pullback | 2-day RSI, inverted | Sharp index dips tend to bounce (Baltussen et al.) | Dev no (-0.09). Holdout yes (0.22) |
| Calm | India VIX rank over 1 year | Volatility clusters; a risk gauge, not a forecast | Yes in both (0.05 / 0.40) |
| Macro pressure | 20-day moves in USD/INR and Brent | India imports ~85% of its oil; a weak rupee goes with outflows | No effect (-0.03 / -0.02) |
| **Crash attention (ours)** | Wikipedia pageviews of 4 crash/recession articles, 7-day mean vs 90-day median, lagged 2 days | People look up "stock market crash" before they sell | Dev yes (0.06). Holdout no (-0.28) |

**Where our own factor came from.** Moat et al. (2013) found that rising views of financial
Wikipedia pages came before falls in the Dow. We built a version from the free Wikimedia
pageviews API, fixed its sign (a surge is bearish) before testing, and used a ratio so the long
decline in Wikipedia traffic cancels out. It looked useful on development data and was not on the
holdout, which matches Challet and Ayed's (2013) warning about this kind of signal.

**Strategy.** Size each trade so the initial stop (3 ATR below entry) loses 2% of equity, never
more than 100% invested. The stop trails up and never down. Exit on the stop or the sell line.

**Targets and limits.** Monthly target +1%: once reached, no new trades that month and the stop
tightens to 1.5 ATR. Monthly loss limit -4% (flat until next month), drawdown breaker -12% with a
20-day cool-off, and a -20% total-loss switch that turns the system off.

**Backtest.** Decide at the close, fill at the next open, 7.5 bps cost per side, stops fill at
the open when the market gaps. Rules were designed on 2016-07 to 2022-12 and tested on 2023-01 to
2026-12.

| Holdout | Return per year | Largest drawdown | Sharpe |
|---|---|---|---|
| FiveFactor | +0.38% | -12.93% | 0.10 |
| Buy and hold | +9.87% | -15.23% | 0.89 |
| Buy and hold at the same 39% exposure | +3.91% | -6.18% | 0.89 |

The monthly target was reached in 11 of 48 months (average month +0.05%). Development gave
+3.52% a year. Full numbers: [BACKTEST_REPORT.md](BACKTEST_REPORT.md).

## Limits

- **The holdout was run twice, so it is no longer fully unseen.** The first run showed +5.03% a
  year. An independent review then found two bugs (see the AI log). We fixed them, re-ran the
  same parameter grid on development data, and ran the holdout again: +0.38%. We report the
  second number. We made no rule changes in response to it.
- **The decisions did not add return.** The system trails buy and hold at equal exposure in both
  periods. No factor except Calm helped in both periods.
- **The monthly target rule costs return.** On development data, removing it raises the return
  from 3.5% to 5.5% a year: it stops trading in exactly the months that trend.
- A stop is not a guarantee: the worst trade lost 4.0% against a 2% plan, because of a gap.
- The 90% interval for the holdout Sharpe is -0.70 to 1.11. Four years cannot prove skill either way.
- Yahoo's ETF data has bad prints, so each day's open, high and low are rebuilt from the index.
  With pure index bars instead, the holdout result is -0.07% a year: the conclusion does not change.
- English Wikipedia is read worldwide, so our factor measures global fear, not Indian fear.

## What we left out, and why

- **Short selling.** Retail accounts cannot hold ETF shorts overnight on NSE; futures are a second product.
- **Fitted factor weights.** Five weights on six years of data would fit noise.
- **A redesign after the bad holdout result.** Changing rules because of a holdout number, then
  quoting that same holdout, would make the test worthless.
- **Interest on idle cash, tax, and historical cost rates.** Today's cost rates apply to every year.
- **FII flows, Google Trends, news tone.** No free daily history that we could verify.

## AI log

Claude (Anthropic) wrote the code, tests and documents under our direction and ran the research.
A second Claude instance reviewed the backtest without seeing the first one's conclusions.

| What AI got wrong | What we changed or rejected |
|---|---|
| **Leaked the future into fill prices.** It rebuilt each day's open from that same day's ETF close. Found by the review, after the first holdout run. | Open now uses only the previous close; a test proves it. Holdout fell from +5.03% to +0.38% together with the next fix. |
| **Monthly target did not lock.** Code re-opened trading when equity slipped back under +1%; the docs said "no new trades that month". 18 of 60 holdout trades broke the stated rule. | Target and loss limit now latch until month end. |
| First backtest used Yahoo's raw ETF open/high/low; freak prints hit stops. | Rebuilt bars from the index. |
| Guessed costs at 15 bps per side. | ETF delivery STT is 0.001%, not the 0.1% on stocks. Now 7.5 bps, stress-tested at double. |
| Proposed a +2% monthly target (27% a year). | Set +1% and report the misses. |
| Lagged Wikipedia data 1 day; publication time is not guaranteed. | Lagged 2 days. |
| Wrote "the system offers a smaller drawdown" and "the rules held up on unseen data". | Both false against the numbers. Rewrote the report summary to state figures only. |
| Annualised with 252 days a year; computed Sortino and the equal-exposure benchmark wrongly. | Fixed all three. |
| Sizing at 1% risk left the system 20% invested. | Raised to 2% after seeing development results. A choice made with dev data, disclosed here. |

Backtests run on development data while choosing settings: 20 (2 early runs, the 9-run grid, and
the same grid again after the bug fixes). Rules were committed before each holdout run
(`e4c514b`, then `c0766bc`).
