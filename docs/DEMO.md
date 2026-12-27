# Demo script (about three minutes)

Start the app: `uv run uvicorn fivefactor.api:app --port 8000`, then open http://localhost:8000.

1. **Today's decision.** The top of the page shows the action, the score, and the sentence
   explaining it. The five bars are the factor scores behind it.
2. **The five factors.** One card each: what it asks, why we chose it, and whether the backtest
   says it helped. Point at the Wikipedia factor: it is our own.
3. **Backtest, holdout.** This period was not looked at until the rules were committed. Read the
   headline tiles, then the equity curve against buy and hold. Say plainly: it trails buy and
   hold on return and has a smaller drawdown.
4. **Switch to Development.** The numbers are close to the holdout's. That is the evidence the
   rules were not fitted to noise.
5. **Did each piece help?** Removing any factor lowers the holdout Sharpe. On development data
   the pullback factor hurt; we kept it rather than drop it after the fact.
6. **Risk management.** Walk down the ladder: per trade, per month, drawdown, total. Show the
   worst trade against the 2% plan and explain the gap.
7. **Trade log.** Click any trade: both the entry and the exit have a written reason.
8. **Try it yourself.** Set the pullback weight to 0 and run. This runs on development data only;
   the holdout is locked so it stays an honest test.

In the terminal: `uv run python -m fivefactor today` prints the same decision, and
`uv run pytest` runs the 22 checks.
