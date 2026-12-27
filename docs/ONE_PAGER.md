# FiveFactor: design, limits and AI log

Dumroo Hackathon 2026, Problem 1. One product (NIFTYBEES ETF, NIFTY 50), one market (NSE cash),
long or flat, daily data from July 2015 to December 2026, paper money in Dumroo Coins (DC).

**Result in one line:** on the holdout the system made +1.61% a year with a 13% drawdown, against
+9.87% for buy and hold. It protects capital but does not beat simply owning the index.

## Design

Five factors each score from -1 (avoid) to +1 (own). The engine averages them with equal weights.
The index drifts up, so the system owns it unless the factors are clearly negative: BUY when
flat and the score is at or above -0.10, SELL when it falls to -0.30. Every decision carries a
sentence naming the factors that drove it.

| Factor | Input | Why | Sharpe lost when removed (dev / holdout) |
|---|---|---|---|
| Trend | Price vs 200-day average | Direction persists (Faber 2007) | 0.06 / 0.19: helped |
| Pullback | 2-day RSI, inverted | Sharp dips tend to bounce (Baltussen et al. 2019) | -0.12 / -0.01: did not help |
| Calm | India VIX rank over 1 year | Volatility clusters; a risk gauge | 0.20 / 0.08: helped |
| Macro pressure | 20-day moves in USD/INR and Brent | India imports ~85% of its oil | 0.09 / 0.14: helped |
| **Crash attention (ours)** | Wikipedia pageviews of 4 crash/recession articles, 7-day mean vs 90-day median, lagged 2 days | People read about crashes before they sell | 0.40 / 0.11: helped |

**Our own factor.** Moat et al. (2013) found that rising views of financial Wikipedia pages came
before falls in the Dow. We built ours from the free Wikimedia pageviews API and fixed its sign
(a surge is bearish) before any test.

**Strategy.** Size each trade so the first stop (3 ATR below entry) loses 2% of equity, never
above 100% invested. The stop trails up, never down. Exit on the stop or the sell line.

**Targets and limits.** Monthly target +1% (a yardstick). Monthly loss limit -4%, then flat until
next month. Drawdown breaker -12% with a 20-day cool-off. Total-loss switch at -20%.

**Backtest.** Decide at the close, fill at the next open, 7.5 bps cost per side, stops fill at the
open when the market gaps. Designed on 2016-07 to 2022-12, tested on 2023-01 to 2026-12.

| | Return per year | Largest drawdown | Sharpe | Months at target |
|---|---|---|---|---|
| Development | +6.99% | -10.37% | 1.06 | 28 of 78 |
| **Holdout** | **+1.61%** | **-13.25%** | **0.27** | **15 of 48** |
| Holdout, buy and hold | +9.87% | -15.23% | 0.89 | |
| Holdout, buy and hold at the same 55% exposure | +5.50% | -8.64% | 0.89 | |

## Limits

- **The holdout has been run three times.** Run 1 (+5.03%) was inflated by two bugs. Run 2
  (+0.38%) was the honest result for version 1. We then redesigned on development data only and
  ran it again: +1.61%. Three looks make the last figure less trustworthy than a first look.
- **The decisions did not add return on the holdout.** They beat equal-exposure buy and hold on
  development data (+6.99% against +6.67%, with half the drawdown) and lost to it on the holdout.
- **2023 made all the profit.** 2024 was +1.5%, 2025 -1.3%, 2026 -5.8%: stops and re-entries lost
  money in a choppy market.
- A stop is not a guarantee: the worst trade lost 4.0% against a 2% plan, because of a gap.
- The 90% interval for the holdout Sharpe is -0.50 to 1.20. Four years cannot prove skill.
- Yahoo's ETF data has bad prints, so each day's open, high and low are rebuilt from the index.
- English Wikipedia is read worldwide: our factor measures global fear, not Indian fear.

## What we left out, and why

- **Short selling.** ETF shorts cannot be held overnight on NSE; futures are a second product.
- **Fitted factor weights.** Five weights on six years of data would fit noise.
- **Stopping for the month once the target is hit.** Version 1 did this. It cost about 2% a year
  on development data, so it is now an off-by-default switch.
- **A fourth redesign.** Tuning again after this holdout result would be fitting to the test.
- **Interest on idle cash, tax, historical cost rates, FII flows, Google Trends.** No verified free data, or out of scope.

## AI log

Claude (Anthropic) wrote the code, tests and documents under our direction and did the research.
A second Claude instance reviewed the backtest without seeing the first one's conclusions.

| What AI got wrong | What we changed or rejected |
|---|---|
| **Leaked the future into fill prices**: built each day's open from that day's close. Found by the review after holdout run 1. | Open now uses only the previous close, with a test. |
| **Monthly target did not lock** though the docs said it did. | Fixed; with the fix above, the holdout fell from +5.03% to +0.38%. |
| **Designed version 1 to need positive evidence to buy.** It sat in cash 61% of the time in a rising market. | Version 2 owns the index unless the evidence is negative. |
| Assumed dips bounce. On development data the day after a dip was worse than average at our fill time. | Kept the factor (flipping it did not help either) and report that it adds nothing. |
| Used Yahoo's raw ETF bars; freak prints hit stops. | Rebuilt bars from the index. |
| Guessed costs at 15 bps per side; proposed a +2% monthly target. | 7.5 bps (ETF delivery STT is 0.001%); target +1%. |
| Wrote "smaller drawdown" and "the rules held up" when the numbers said otherwise. | Report text is now generated from the figures. |
| Got CAGR, Sortino and the equal-exposure benchmark wrong. | Fixed all three. |

About 55 backtests were run on development data: 20 for version 1 and 35 for the redesign, the
last 12 being the grid in the report. Rules were committed before each holdout run (`e4c514b`,
`c0766bc`, `8abe209`).
