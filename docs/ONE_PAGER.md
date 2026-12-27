# FiveFactor: design, limits and AI log

Dumroo Hackathon 2026, Problem 1. One product (NIFTYBEES ETF, NIFTY 50), one market (NSE cash),
long or flat, daily data, paper money in Dumroo Coins (DC).

**Result in one line:** on older data (2009 to 2015) the system made about +4% a year against
+17.7% for buy and hold. It makes money and holds less in rough markets, but its timing does not
beat simply holding the same amount of the index, whether a formula or Claude makes the call.

## Design

Five factors each score from -1 (avoid) to +1 (own), smoothed over about two weeks.

| Factor | Input | Sharpe lost when removed (design / final test) |
|---|---|---|
| Trend | Price vs 200-day average (Faber 2007) | -0.15 / -0.10: did not help |
| Pullback | 2-day RSI, inverted (Baltussen et al. 2019) | 0.05 / -0.16: mixed |
| Calm | India VIX rank over one year | 0.12 / 0.02: helped in design |
| Macro pressure | 20-day moves in USD/INR and Brent | 0.04 / 0.00: little effect |
| **Crash attention (ours)** | Wikipedia pageviews of 4 crash articles, 7-day mean vs 90-day median, lagged 2 days | 0.14 / not tested: helped in design |

**Our own factor** follows Moat et al. (2013): people read about crashes before they sell. Its
sign was fixed before any test. Pageviews start in July 2015, so it is not in the final test.

**Two traders, same factors, same risk rules.** The *fixed formula* averages the scores: hold
nothing at -0.30, a full position at +0.10, a share in between. *Claude as the trader* reads the
rulebook and the scores (now, a week ago, a month ago) and picks 0, 25, 50, 75 or 100%. Claude
never sees the date, price or ticker, so it cannot recall what the market did next; that is what
makes backtesting it fair. Its 4,101 answers are saved in `data/agent/` and replayed.

**Risk, enforced by code for both.** Size capped so a stop-out (3 ATR below the first buy, on a
closing price) costs about 3%. Trade only when wanted and held size differ by 20%. Monthly
target +1% (a yardstick). Monthly loss limit -4%. Drawdown breaker -12% with a 20-day cool-off.
Total-loss switch -20%. Costs 7.5 bps per side; decide at the close, fill at the next open.

| | Return per year | Largest drawdown | Sharpe | Months at +1% |
|---|---|---|---|---|
| Design 2016-26: formula / Claude | +7.77% / +7.76% | -13.85% / -14.24% | 0.97 / 0.97 | 54 / 53 of 126 |
| Design: buy and hold | +12.42% | -36.34% | 0.90 | |
| **Final test 2009-15: formula / Claude** | **+4.08% / +3.81%** | **-22.70% / -23.30%** | **0.48 / 0.45** | **26 / 24 of 75** |
| Final test: buy and hold | +17.69% | -27.89% | 0.94 | |
| Final test: constant 53% invested | +9.50% | -15.39% | 0.94 | |

## Limits

- **The final-test row is a second look.** The blind runs gave +4.06% (formula) and +0.42%
  (Claude). They showed that a stop firing on any intraday touch sold into the 5 October 2012
  flash crash. Version 4 fires only on a close below the stop. It was checked on design data and
  committed before the rerun, but the rerun is not blind.
- **No timing skill shown.** With the timing of its views shuffled, the formula's real order beat
  85 of 200 runs on the final test and Claude's beat 62 of 200. Both lost to a constant 53%.
- **Claude matched the formula; it did not beat it.** Its answers are one draw: asked again it
  repeated 120 of 120 random days but only 19 of 24 borderline ones.
- **The final test differs:** the index stands in for the ETF, and it has four factors.
- **Limits are triggers, not caps:** worst trade -5.8% against a 3% plan; worst fall 22.7%
  against a 12% breaker. Factor verdicts are inside the noise: trend's flipped between versions.

## What we left out, and why

- **Insider buying, a sixth factor:** built from NSE's insider register and given each factor's seat
  in turn on design data. Every swap cut Sharpe (0.97 to 0.76-0.87) and deepened the worst fall.
  The register also has nothing before late 2015 or after April 2026.
- **Short selling:** ETF shorts cannot be held overnight on NSE. **Fitted weights:** would fit noise.
- **A trailing stop and a stop-at-target rule:** built, tested, removed. They sold into recoveries.
- **Dates, prices or news for Claude:** look-ahead. **A trained decision model:** too little data.
- **Retuning Claude's prompt after its test. Interest on cash, tax, past cost rates.**

## AI log

Claude (Anthropic) wrote the code, tests and documents under our direction. A second Claude
instance reviewed the backtest without seeing the first one's conclusions. The web
interface was rebuilt by Claude from a design we supplied, in plain JavaScript with no build step.

| What AI got wrong | What we changed or rejected |
|---|---|
| Leaked the future into fill prices; the monthly target did not lock. | Found by the review. First test fell from +5.03% to +0.38%. |
| Versions 1 and 2 sat in cash or sold every dip. | Version 3: smoothed score, graded size, fixed stop. |
| Offered to keep tuning on 2023-26 after three looks. | Rejected. Moved to older, unseen data. |
| Said an LLM trader could not be tested fairly, then that it would lift results. | Found a fair test (hide the date, save every answer). It did not lift results. |
| Its intraday stop sold into a flash crash. | Version 4, close-only stop; rerun labelled a second look. |
| Raw Yahoo bars, a 15 bps cost guess, "smaller drawdown" when it was not. | Rebuilt bars from the index; 7.5 bps; report text is generated from figures. |

About 170 backtests ran on design data. Rules were committed before every test run
(`e4c514b`, `c0766bc`, `8abe209`, `d187b6e`, `8c0ba42`, `e1095a4`).
