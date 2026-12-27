# Demo script (about three minutes)

Start the app: `uv run uvicorn fivefactor.api:app --port 8000`, then open http://localhost:8000.

1. **Today's decision.** The top of the page shows the action, the score, and the sentence
   explaining it. The five bars are the factor scores behind it.
   Flip **Who decides?** to Claude: same factors, same risk limits, but Claude picks the size.
   Click **Ask Claude to decide** and open "Exactly what Claude was sent": scores only, no date
   or price. Say why: Claude has read market history, so hiding the date is what makes its
   backtest fair. Code caps its size and places the stop; Claude cannot override that.
2. **The five factors.** One card each: what it asks, why we chose it, and whether the backtest
   says it helped. Point at the Wikipedia factor: it is our own.
3. **Backtest, final test.** Read the headline tiles, then the account curve against buy and
   hold. Say it plainly: on 2009 to 2015 it made 4.1% a year and buy and hold made 17.7%. It
   made money, but holding a constant 53% would have made more. Flip to Claude: 3.8% a year,
   about the same. Say it: the AI trader matched the formula and did not beat it.
4. **Switch to Design 2016-26.** Here it made 7.8% a year with a 14% worst fall, against 36% for
   buy and hold. The gap between the two periods is the cost of judging a system on the data it
   was designed on.
5. **Did each piece help?** Calm and our Wikipedia factor helped in the design period. No factor
   clearly helped in both, and the verdict on trend flipped between versions 3 and 4, so these
   differences are inside the noise. The Wikipedia factor could not be tested on the older data,
   because pageviews start in 2015.
6. **Risk management.** Walk down the ladder: per trade, per month, drawdown, total. Point out
   that the drawdown breaker tripped more than once, so the worst fall went past 12%. Tell the
   flash-crash story: on 5 October 2012 a mistaken order crashed the index 16% for minutes and
   the old intraday stop sold at the bottom. The stop now acts only on the closing price.
7. **How we got here.** Six test runs. A second AI found the first had leaked the day's close
   into the opening fill price: +5.0% became +0.4%. Version 2 made +1.6%. After three looks at
   2023 to 2026 we stopped using it as a test, redesigned, and ran version 3 once on older data:
   +4.06%. Claude as the trader, run once: +0.42%. The stop fix came after those two blind runs,
   so today's final-test figures are a second look, and the page says so.
8. **Trade log.** Click any trade: both the entry and the exit have a written reason.
9. **Try it yourself.** Set smoothing to 1 day and run: the system trades far more and earns
   less. This runs on the design period only; the final test is locked.

In the terminal: `uv run python -m fivefactor today` prints the same decision, and
`uv run pytest` runs the 29 checks.
