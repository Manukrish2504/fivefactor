# FiveFactor: design, limits and AI log

Dumroo Hackathon 2026, Problem 1. One product (NIFTYBEES ETF, NIFTY 50), one market (NSE cash),
long or flat, daily data, paper money in Dumroo Coins (DC).

**Result in one line:** on older data it had never seen (2009 to 2015) the system made +4.06% a
year, against +17.69% for buy and hold. It makes money and cuts risk in rough markets, but its
timing does not beat simply holding the same amount of the index.

## Design

Five factors each score from -1 (avoid) to +1 (own). The engine averages them with equal weights
and smooths the result over about two weeks. Position size is graded: nothing at a score of -0.30
or lower, a full position at +0.10 or higher, a share in between. It trades only when the wanted
and held size differ by more than 20% of equity. Every decision carries a sentence naming the
factors behind it.

| Factor | Input | Why | Sharpe lost when removed (design / final test) |
|---|---|---|---|
| Trend | Price vs 200-day average | Direction persists (Faber 2007) | 0.05 / 0.29: helped |
| Pullback | 2-day RSI, inverted | Sharp dips tend to bounce (Baltussen et al. 2019) | 0.05 / -0.15: mixed |
| Calm | India VIX rank over 1 year | Volatility clusters; a risk gauge | 0.29 / 0.00: helped in design only |
| Macro pressure | 20-day moves in USD/INR and Brent | India imports ~85% of its oil | 0.01 / 0.03: little effect |
| **Crash attention (ours)** | Wikipedia pageviews of 4 crash/recession articles, 7-day mean vs 90-day median, lagged 2 days | People read about crashes before they sell | 0.03 / not tested |

**Our own factor.** Moat et al. (2013) found that rising views of financial Wikipedia pages came
before falls in the Dow. We built ours from the free Wikimedia pageviews API and fixed its sign
(a surge is bearish) before any test. Pageview data starts in July 2015, so it could not be part
of the final test.

**Strategy and risk.** The position is capped so that a stop-out (3 ATR below the first buy)
costs about 3% of equity. Monthly target +1% (a yardstick). Monthly loss limit -4%, then flat
until next month. Drawdown breaker -12% with a 20-day cool-off. Total-loss switch at -20%.

**AI analyst.** On request, Claude reads the day's numbers, reviews the rules' decision with
typed answers (agree or not, how clear-cut, which factors conflict, biggest risk) and makes its
own: a position size from a fixed menu. Code caps that size with the same risk rule and turns it
into an order, so Claude cannot take more risk than the rules. The typed-answer idea comes from
"system one" decision models such as Jev. Claude's decision is shown beside the rules' for the
latest day only. It is not in the backtest and has no track record.

**Backtest.** Decide at the close, fill at the next open, 7.5 bps cost per side, stops fill at the
open when the market gaps.

| | Return per year | Largest drawdown | Sharpe | Months at target |
|---|---|---|---|---|
| Design period, 2016-07 to 2026-12 | +7.53% | -14.28% | 0.95 | 55 of 126 |
| Buy and hold, same period | +12.42% | -36.34% | 0.90 | |
| **Final test, 2009-04 to 2015-06** | **+4.06%** | **-23.86%** | **0.47** | **24 of 75** |
| Buy and hold, same period | +17.69% | -27.89% | 0.94 | |
| Constant 53% invested, same period | +9.48% | -15.34% | 0.94 | |

## Limits

- **This is the fourth test.** Versions 1 and 2 were tested on 2023 to 2026 three times (+5.03%
  with bugs, +0.38%, +1.61%). That period then became design data. Version 3 was committed, older
  data was downloaded, and it was run once.
- **The final test differs from the design period.** It trades the NIFTY 50 index itself (the
  ETF's early history is patchy) and uses four factors (no Wikipedia data).
- **The timing did not add return.** It lost to a constant 53% position on the final test.
- **The drawdown breaker does not cap losses.** It trips at -12%, waits, and can trip again: the
  final test fell 23.9% from its peak.
- **The result is fragile.** Changing costs alone moves the final-test return between 1.3% and
  4.1% a year, and its Sharpe interval is -0.30 to 1.22.
- A stop is not a guarantee: the worst trade lost 5.1% against a 3% plan, because of a gap.

## What we left out, and why

- **Short selling.** ETF shorts cannot be held overnight on NSE; futures are a second product.
- **Fitted factor weights.** Five weights on ten years of data would fit noise.
- **A trailing stop and a stop-trading-at-target rule.** Both were built, tested and removed: they
  sold into dips that recovered and sat out the best months.
- **An LLM or a trained model in the backtest.** An LLM has read about every market move in
  our data, so backtesting it is look-ahead. The open-source Jev model ships untrained, and we
  have about 2,500 rows and no unseen data left to train and test one.
- **A fifth redesign.** No unseen data is left to test it on.
- **Interest on idle cash, tax, historical cost rates, FII flows, Google Trends.**

## AI log

Claude (Anthropic) wrote the code, tests and documents under our direction and did the research.
A second Claude instance reviewed the backtest without seeing the first one's conclusions.

| What AI got wrong | What we changed or rejected |
|---|---|
| **Leaked the future into fill prices**: built each day's open from that day's close. | Found by the review. Open now uses only the previous close, with a test. |
| **Monthly target did not lock** though the docs said it did. | Fixed. With the fix above, the first test fell from +5.03% to +0.38%. |
| **Version 1 needed positive evidence to buy** and sat in cash 61% of the time. | Version 2 lowered the lines: +1.61%. |
| **Version 2 went all in or all out on a noisy daily score, with a trailing stop.** It kept selling dips. | Version 3: smoothed score, graded size, fixed stop. |
| Offered to keep tuning on the 2023 to 2026 test after three looks. | Rejected. We moved to older, unseen data instead. |
| Was asked to put an LLM in the decision loop to lift results. | Rejected for the backtest as look-ahead. Built a live analyst that decides inside the risk cap, labelled untested. |
| Used Yahoo's raw ETF bars; freak prints hit stops. | Rebuilt open, high and low from the index. |
| Guessed costs at 15 bps per side; proposed a +2% monthly target. | 7.5 bps (ETF delivery STT is 0.001%); target +1%. |
| Wrote "smaller drawdown" and "the rules held up" when the numbers said otherwise. | Report text is generated from the figures. |

About 170 backtests were run on design data. Rules were committed before every test run
(`e4c514b`, `c0766bc`, `8abe209`, `d187b6e`).
