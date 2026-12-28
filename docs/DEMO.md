# Demo script (about three minutes)

Start the app: `uv run uvicorn fivefactor.api:app --port 8000`, then open http://localhost:8000.
[demo.mp4](../public/demo.mp4) is a narrated, captioned recording of the same walk (a little over three minutes).
The app is five screens, picked from the bar at the top: Today, Backtest, Risk, Trades, Try it.

1. **Today.** One word, the order, and the sentence explaining it. The 100 dots are the account:
   blue dots are invested, amber ones are about to be bought or sold, hollow ones stay in cash.
   On the right are the five factor scores. Open **Crash attention**: it is our own factor, built
   from Wikipedia pageviews, and the chips say whether the backtest found it helped.
2. **Ask Claude.** Click **Ask Claude to decide**. A few seconds later Claude's own answer for the
   same day appears: the size it wanted, what the risk rule allows, and its reason. Open "See
   exactly what Claude was sent": scores only, no date or price. Say why: Claude has read market
   history, so hiding the date is what makes its backtest fair. Code caps its size and places the
   stop; Claude cannot override that. Then flip **Decided by** to Claude: every screen now shows
   Claude as the trader.
3. **Backtest, final test.** Read the headline out loud: 4.1% a year against 17.7% for holding the
   index. It made money, but always holding 53% would have made more. The Claude row: 3.8%, about
   the same. The AI trader matched the formula and did not beat it.
4. **Months and Years.** The Months view counts how many months reached the 1% target. Then switch
   to **Design 2016-26**: 7.8% a year with a 14% worst fall, against 36% for holding the index. The
   gap between the two periods is the cost of judging a system on the data it was designed on.
5. **What helped.** Each factor taken away in turn. Calm and our Wikipedia factor helped in the
   design period. No factor clearly helped in both, and the verdict on trend flipped between
   versions 3 and 4, so these differences are inside the noise. Open **Insider buying**: a sixth
   factor we built from NSE's insider register, tested in each factor's seat, and left out because
   every swap made the system worse.
6. **Risk.** Four limits on one scale: per trade, per month, fall from the peak, total. Three were
   overshot and the page says so, because limits are checked at the close. Tell the flash-crash
   story: on 5 October 2012 a mistaken order crashed the index 16% for minutes and the old
   intraday stop sold at the bottom. The stop now acts only on the closing price. On the right,
   open "The final test is a second look".
7. **How we got here.** Six test runs. A second AI found the first had leaked the day's close
   into the opening fill price: +5.0% became +0.4%. Version 2 made +1.6%. After three looks at
   2023 to 2026 we stopped using it as a test, redesigned, and ran version 3 once on older data:
   +4.06%. Claude as the trader, run once: +0.42%. The stop fix came after those two blind runs,
   so today's final-test figures are a second look.
8. **Trades.** Back on Backtest, point at a day on the chart and click **See this day's trade**.
   Step through the orders with the arrows: each one has a written reason and the factor scores
   behind it.
9. **Try it.** Switch Trend off, or drag "Average the score over" to 1 day: the server runs the
   whole backtest again and the headline says what changed. Design period only; the final test
   is locked.

In the terminal: `uv run python -m fivefactor today` prints the same decision, and
`uv run pytest` runs the 34 checks.
