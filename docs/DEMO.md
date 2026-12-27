# Demo script (about three minutes)

Start the app: `uv run uvicorn fivefactor.api:app --port 8000`, then open http://localhost:8000.

1. **Today's decision.** The top of the page shows the action, the score, and the sentence
   explaining it. The five bars are the factor scores behind it.
2. **The five factors.** One card each: what it asks, why we chose it, and whether the backtest
   says it helped. Point at the Wikipedia factor: it is our own.
3. **Backtest, holdout.** Read the headline tiles, then the equity curve against buy and hold.
   Say it plainly: on unseen data the system returned about 0.4% a year and buy and hold made
   9.9%. It did not work.
4. **Switch to Development.** Here it made 3.5% a year. The gap between the two periods is the
   cost of judging a system on the data it was designed on.
5. **Did each piece help?** Only the Calm factor helped in both periods. Our Wikipedia factor
   helped on development data and hurt on the holdout. The monthly target rule cost about 2% a
   year on development data.
6. **Risk management.** Walk down the ladder: per trade, per month, drawdown, total. Show the
   worst trade against the 2% plan and explain the gap. Then tell the story of the review: a second AI
   found that the first had leaked the day's close into the opening fill price. Fixing it took the
   holdout from +5.0% to +0.4% a year, and we kept the fix.
7. **Trade log.** Click any trade: both the entry and the exit have a written reason.
8. **Try it yourself.** Set the pullback weight to 0 and run. This runs on development data only;
   the holdout is locked so it stays an honest test.

In the terminal: `uv run python -m fivefactor today` prints the same decision, and
`uv run pytest` runs the 24 checks.
