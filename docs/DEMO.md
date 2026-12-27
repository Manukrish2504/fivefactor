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
   hold. Say it plainly: on 2009 to 2015, data the system had never seen, it made 4.1% a year and
   buy and hold made 17.7%. It made money, but holding a constant 53% would have made more.
   Flip to Claude: 0.4% a year. Most of that gap is one day, the 5 October 2012 flash crash,
   which hit Claude's stop and missed the formula's. Say it: the AI trader did not beat the formula.
4. **Switch to Design 2016-26.** Here it made 7.5% a year with a 14% worst fall, against 36% for
   buy and hold. The gap between the two periods is the cost of judging a system on the data it
   was designed on.
5. **Did each piece help?** Trend helped in both periods. Calm helped only in the design period.
   Our Wikipedia factor could not be tested on the older data, because pageviews start in 2015.
6. **Risk management.** Walk down the ladder: per trade, per month, drawdown, total. Point out
   that the drawdown breaker tripped more than once, so the worst fall went past 12%.
7. **How we got here.** Five test runs. A second AI found the first had leaked the day's close
   into the opening fill price: +5.0% became +0.4%. Version 2 made +1.6%. After three looks at
   2023 to 2026 we stopped using it as a test, redesigned, and ran version 3 once on older data.
8. **Trade log.** Click any trade: both the entry and the exit have a written reason.
9. **Try it yourself.** Set smoothing to 1 day and run: the system trades far more and earns
   less. This runs on the design period only; the final test is locked.

In the terminal: `uv run python -m fivefactor today` prints the same decision, and
`uv run pytest` runs the 28 checks.
