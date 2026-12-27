# FiveFactor: design, limits and AI log

Dumroo Hackathon 2026, Problem 1. One product (NIFTYBEES ETF, NIFTY 50), one market (NSE cash),
long or flat, daily data from July 2015 to December 2026, paper money in Dumroo Coins (DC).

## Design

Five factors each give a score from -1 (avoid) to +1 (own). The engine averages them with equal
weights. Flat: BUY when the score is 0 or higher. Long: SELL when it falls to -0.20. Every
decision carries a sentence naming the factors that drove it.

| Factor | Input | Why we chose it | Helped? (Sharpe lost when removed: dev / holdout) |
|---|---|---|---|
| Trend | Price vs 200-day average | Direction persists (Faber; Moskowitz et al.) | Yes: 0.13 / 0.35 |
| Pullback | 2-day RSI, inverted | Sharp index dips tend to bounce (Baltussen et al.) | Mixed: hurt by 0.17 on dev, helped by 0.14 on holdout |
| Calm | India VIX rank over 1 year | Volatility clusters; a risk gauge, not a forecast | Yes: 0.10 / 0.50 |
| Macro pressure | 20-day moves in USD/INR and Brent | India imports ~85% of its oil; weak rupee goes with outflows | Barely on dev (0.02), yes on holdout (0.43) |
| **Crash attention (ours)** | Wikipedia pageviews of 4 crash/recession articles, 7-day mean vs 90-day median, lagged 2 days | People look up "stock market crash" before they sell | Yes: 0.15 / 0.21 |

**Where our own factor came from.** Moat et al. (2013) found that rising views of financial
Wikipedia pages came before falls in the Dow. We built an Indian-market version from the free
Wikimedia pageviews API, fixed its sign (a surge is bearish) before testing, and used a ratio so
the long decline in Wikipedia traffic cancels out.

**Strategy.** Size each trade so the initial stop (2.5 ATR below entry) loses 2% of equity, never
more than 100% invested. The stop trails up and never down. Exit on the stop or the sell line.

**Targets and limits.** Monthly target +1%: once reached, no new trades that month and the stop
tightens to 1.5 ATR. Monthly loss limit -4%, drawdown breaker -12% with a 20-day cool-off, and a
-20% total-loss switch that turns the system off.

**Backtest.** Decide at the close, fill at the next open, 7.5 bps cost per side, stops fill at
the open when the market gaps. Rules were designed on 2016-07 to 2022-12, committed
(`e4c514b`), then run once on 2023-01 to 2026-12.

| Holdout | Return per year | Largest drawdown | Sharpe |
|---|---|---|---|
| FiveFactor | +5.03% | -11.01% | 0.73 |
| Buy and hold | +10.11% | -15.23% | 0.88 |
| Buy and hold at the same 57% exposure | +6.05% | -10.00% | 0.84 |

The monthly target was reached in 18 of 48 months (average month +0.42%). Full numbers:
[BACKTEST_REPORT.md](BACKTEST_REPORT.md).

## Limits

- **It trails buy and hold, and trails buy and hold at equal exposure.** The decisions did not
  add return on this data. What the system gives is fixed rules and a capped loss.
- The 90% interval for the holdout Sharpe is -0.10 to 1.69. Four years cannot prove skill.
- Only trend works alone in both periods. The other four help only in combination.
- A stop is not a guarantee: the worst trade lost 5.2% against a 2% plan (a gap, 2016).
- Costs matter: at 30 bps round trip the holdout return falls to 2.2% a year.
- English Wikipedia is read worldwide, so our factor measures global fear, not Indian fear.
- Yahoo's ETF data has bad prints: two bars at 1/10th price after the 2019 split (repaired), and
  noisy open/high/low, so each day's shape is rebuilt from the index around the ETF close.

## What we left out, and why

- **Short selling.** Retail accounts cannot hold ETF shorts overnight on NSE; futures are a second product.
- **Fitted factor weights.** Five weights on six years of data would fit noise. Equal weights have no parameters.
- **Interest on idle cash.** A liquid fund would add roughly 2 to 3% a year. We left it out so the
  result shows the decisions alone.
- **Tax, and historical cost rates.** Today's rates are applied to every year.
- **FII flows, Google Trends, news tone.** No free daily history that we could verify.
- **Walk-forward re-tuning and a second instrument.** One clean split was all 24 hours allowed.

## AI log

Claude (Anthropic) wrote the code, tests and documents under our direction, and ran the research.

| What AI got wrong or proposed | What we changed or rejected |
|---|---|
| First backtest used Yahoo's raw ETF open/high/low. Freak prints hit stops; it lost 14% on dev. | Rebuilt open/high/low from the index, kept ETF closes. |
| Guessed costs at 15 bps per side before checking the rates. | ETF delivery STT is 0.001%, not the 0.1% charged on stocks. Now 7.5 bps per side, stress-tested at double. |
| Proposed a +2% monthly target. | That is 27% a year, above the index. Set +1% and report the misses. |
| Lagged Wikipedia data by 1 day. | Publication time is not guaranteed. Lagged 2 days. |
| First sizing (1% risk) left the system 20% invested. | Raised to 2% after seeing dev results. This is a choice made with dev data, and we say so. |
| Report draft said the system "offers a smaller drawdown". | False against equal-exposure buy and hold. Rewrote the summary. |
| Position sizing crashed on a missing ATR. | A test caught it; guarded. |
| Dev test suggested dropping the pullback factor. | Rejected: dropping after the fact is how backtests get overfitted. It then helped on holdout. |

Settings tried on development data: 11 in total (2 early runs, then the 9-run grid in the report).
