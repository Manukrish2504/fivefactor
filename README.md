

https://github.com/user-attachments/assets/3085c72a-bb56-45db-8dd9-f822396c664a

<div align="center">

# FiveFactor

**A trading decision system that weighs five factors, explains every order, and reports what its backtest actually found.**

Dumroo Hackathon 2026 · Problem 1 (Finance) · NIFTYBEES ETF on NSE · paper money in rupees

[![checks](https://github.com/Manukrish2504/fivefactor/actions/workflows/ci.yml/badge.svg)](https://github.com/Manukrish2504/fivefactor/actions/workflows/ci.yml)

[Demo video](docs/demo.mp4) · [One-page write-up](docs/ONE_PAGER.md) · [Backtest report](docs/BACKTEST_REPORT.md) · [Demo script](docs/DEMO.md)

[![Watch the demo video: a narrated walk through the running app](docs/screenshots/video-poster.jpg)](docs/demo.mp4)

*Click the picture to play the narrated demo.*

</div>

## What it does

Each trading day FiveFactor scores five factors and answers one question about the NIFTY 50 ETF:
**buy, sell, hold or stay out**, how much, and why. Two traders can make that call from the same
scores:

- **A fixed formula.** The average score maps straight to a position size.
- **Claude.** It reads the rulebook and the day's scores and picks the size itself. It is shown
  scores only (no date, price or ticker), which is what makes it fair to backtest.

Either way, **code enforces every risk limit**. Neither trader can override a stop or a loss limit.

| | |
|---|---|
| Product and market | NIFTYBEES (NIFTY 50 ETF), NSE cash, long or flat |
| Data | Daily bars, 2007 to 2026, committed in `data/` so results never change |
| Account | ₹10,00,000 (10 lakh) of paper money |
| Costs | 0.075% per side, taken off every order |
| Timing | Decide at the close, fill at the next day's open |
| Tests | 33 automated checks, including proofs that no factor or fill price sees the future |

## Results

| | Return per year | Worst fall | Sharpe | Months at the +1% target |
|---|---|---|---|---|
| **Final test 2009–15: formula** | **+4.08%** | **−22.70%** | **0.48** | **26 of 75** |
| **Final test 2009–15: Claude** | **+3.81%** | **−23.30%** | **0.45** | **24 of 75** |
| Final test: just holding the index | +17.69% | −27.89% | 0.94 | |
| Design 2016–26: formula | +7.77% | −13.85% | 0.97 | 54 of 126 |
| Design 2016–26: Claude | +7.76% | −14.24% | 0.97 | 53 of 126 |
| Design: just holding the index | +12.42% | −36.34% | 0.90 | |

**Both traders made money. Neither beat holding the index. Claude matched the formula and did not
beat it.** We report that plainly:

- The **final test** uses older prices (2009 to 2015) that the rules were not designed on.
- These figures are a **second look** at that test. The first, blind runs gave +4.06% (formula)
  and +0.42% (Claude) and showed an intraday stop selling into a flash crash. One rule changed:
  the stop now acts only on a closing price.
- A **luck test** shuffles when each trader held its views. On the final test the formula beat 85
  of 200 shuffled runs and Claude 62 of 200, so the timing added nothing there. What the system
  offers is a smaller position in rough markets.

- The report also **splits the gap to the index** into the cost of holding less and the cost of
  bad timing (about five points a year on the final test), and re-runs the test from four later
  start dates. The gap is there from every start.

Every run, including the discarded ones, is listed in the [backtest report](docs/BACKTEST_REPORT.md#every-test-run-so-far).

## The five factors

Each factor scores from −1 (stay away) to +1 (own it). All five get an equal vote, and the average
is smoothed over about two weeks.

| Factor | The question it asks | Input | Basis |
|---|---|---|---|
| **Trend** | Is the long-term direction up? | Price against its 200-day average | Faber 2007; Moskowitz, Ooi & Pedersen 2012 |
| **Pullback** | Has price dipped sharply in the last few days? | 2-day RSI, inverted | Baltussen, van Bekkum & Da 2019 |
| **Calm** | Is the market calm or stressed? | India VIX rank within its last year | Moreira & Muir 2017 |
| **Macro pressure** | Are the rupee and crude oil easing or squeezing India? | 20-day moves in USD/INR and Brent | Driesprong, Jacobsen & Maat 2008 |
| **Crash attention** (our own) | Are people suddenly reading about crashes? | Wikipedia pageviews of four crash articles | Idea from Moat et al. 2013; built by us |

**Did each one help?** The backtest removes each factor in turn and runs again. A drop in Sharpe
means the factor was earning its place.

| Removed | Sharpe change, design | Sharpe change, final test |
|---|---|---|
| Trend | +0.15 | +0.10 |
| Pullback | −0.05 | +0.16 |
| Calm | −0.12 | −0.02 |
| Macro pressure | −0.04 | 0.00 |
| Crash attention | −0.14 | not tested (pageviews start in 2015) |

No factor clearly helped in both periods, and the verdict on trend flipped between versions, so
these differences are inside the noise. We say so rather than pick a winner.

**A sixth factor, tested and left out: insider buying.** Built from NSE's public insider-trading
register and given each factor's seat in turn on the design period, it lowered the Sharpe ratio
every time (0.97 down to 0.76–0.87). The register also has no data for the final test or after
April 2026. The test is in the app and the report.

## How a decision is made

The whole path from raw data to a logged order, top to bottom, in the order the code runs it each day. Blue is the factors, amber is Claude, orange is the risk limits, and navy is the order itself.

```mermaid
%%{init: {"flowchart": {"wrappingWidth": 560}}}%%
flowchart TB
    A["<b>1 · DAILY DATA</b><br/>NIFTYBEES open, high, low, close<br/>India VIX · USD/INR · Brent crude<br/>Wikipedia pageviews of four crash articles, used two days late<br/><i>all committed in data/, so results never change</i>"]
    B["<b>2 · FIVE FACTORS</b>, each scored from −1 (stay away) to +1 (own it)<br/><b>Trend</b>: close against its 200-day average<br/><b>Pullback</b>: 2-day RSI, inverted, so a sharp dip scores high<br/><b>Calm</b>: where India VIX sits within its last year<br/><b>Macro pressure</b>: 20-day moves in the rupee and oil<br/><b>Crash attention</b> (our own): last week's reading against the 90-day normal"]
    C["<b>3 · SMOOTH</b><br/>each score is averaged over about two weeks,<br/>so one noisy day cannot flip the decision"]
    D{"<b>4 · WHO DECIDES?</b><br/>the same scores either way"}
    E1["<b>Fixed formula</b><br/>Average the five scores, 20% each<br/>−0.30 or lower: hold nothing<br/>+0.10 or higher: full position<br/>in between: a proportional share"]
    E2["<b>Claude as the trader</b><br/>Sees the scores now, a week ago and a month ago<br/>No date, no price, no ticker<br/>Answers 0, 25, 50, 75 or 100%,<br/>with conviction, main risk and a reason"]
    E3[("Claude's answer saved in data/agent/<br/>4,101 days, replayed by the backtest")]
    F["<b>5 · POSITION SIZE</b>, set by code, not by the trader<br/>Risk cap: with the stop 3 ATR away,<br/>a stop-out should cost about 3% of the account<br/>Take the smaller of the trader's size and the cap"]
    G{"More than 20 points away<br/>from what is held now?<br/>A full exit always counts"}
    H1["Proposal: <b>BUY</b> or <b>SELL</b><br/>to the new size"]
    H2["Proposal: <b>HOLD</b><br/>or <b>STAY OUT</b>"]
    I0["<b>6 · RISK LIMITS</b><br/>checked at every close, for both traders, in this order"]
    I1["Account down 20% from the starting amount?<br/>→ SELL everything, switched off until a person restarts it"]
    I2["Down 12% from its peak?<br/>→ SELL everything, sit out 20 trading days"]
    I3["Down 4% this month?<br/>→ SELL everything, wait for the next month"]
    I4["Close under the stop, 3 ATR below the first buy?<br/>→ SELL everything, wait 5 trading days"]
    I5["A BUY while switched off, cooling off or locked for the month?<br/>→ blocked: HOLD or STAY OUT instead"]
    J["<b>7 · THE ORDER</b><br/>BUY · SELL · HOLD · STAY OUT<br/>with a written reason and the factor scores behind it"]
    K["Filled at the next day's open<br/>0.075% cost taken off each side"]
    L[("Logged: every decision, every trade,<br/>the account value each day")]
    M["<b>8 · WHAT YOU SEE</b><br/>Backtest report: profit by period, win rate, worst fall, results against targets<br/>What-if runs: each factor and each rule removed in turn<br/>The app: Today · Backtest · Risk · Trades · Try it"]

    A --> B --> C --> D
    D -- "formula" --> E1
    D -- "Claude" --> E2 --> E3
    E1 --> F
    E3 --> F
    F --> G
    G -- "yes" --> H1
    G -- "no" --> H2
    H1 --> I0
    H2 --> I0
    I0 --> I1 --> I2 --> I3 --> I4 --> I5 --> J --> K --> L --> M

    classDef data fill:#eef3ff,stroke:#0049ff,color:#0b1f4d
    classDef factor fill:#0049ff,stroke:#0033b3,color:#ffffff
    classDef claude fill:#fff3d6,stroke:#c98a00,color:#3d2a00
    classDef risk fill:#fdebe3,stroke:#bd3f0b,color:#5a1d05
    classDef order fill:#0b1f4d,stroke:#0b1f4d,color:#ffffff
    class A,M data
    class B factor
    class E2,E3 claude
    class I0,I1,I2,I3,I4,I5 risk
    class J,K,L order
```

**Entry, exit and size.** The formula holds nothing when the score is below −0.30, a full position
above +0.10, and a share in between. It trades only when the wanted and held sizes differ by more
than 20 points, so small wobbles do not cost fees.

**Claude as the trader.** Each day Claude receives the rulebook and the five scores as they are
now, a week ago and a month ago, and returns a typed answer: a size (0, 25, 50, 75 or 100%), how
clear-cut the call is, the main risk, and a reason. Its 4,101 answers are saved in `data/agent/`
and replayed by the backtest, so results are repeatable and need no API access. The prompt was
committed before its test and not tuned afterwards.

## Risk management

Four limits, each wider than the last, enforced by code for both traders.

| Limit | Rule | What happened on the final test |
|---|---|---|
| One trade | Size the position so a stop-out costs about 3% of the account | Worst trade lost 5.8% |
| One month | Down 4% in a month: sell and wait for the next month | Worst month was −5.8% |
| Fall from the peak | Down 12% from the high: sell and sit out 20 trading days | Worst fall was 22.7% |
| Total loss | Down 20% from the starting amount: switch off until a person restarts it | Never reached |

Three of the four were overshot, because limits are checked at the close and a breaker can trip
more than once. The Risk screen shows this instead of hiding it. Profit target: +1% a month,
used as a yardstick, not as a reason to stop trading.

## The app

<div align="center">

![A short tour of the five screens](docs/screenshots/tour.gif)

</div>

| Today | Claude, asked live |
|---|---|
| ![Today's decision, the account as 100 dots, and the five factor scores](docs/screenshots/today.png) | ![Claude's live answer, its reason, and exactly what it was sent](docs/screenshots/ask-claude.png) |
| **Backtest** | **Risk** |
| ![Account value against holding the index on the final test](docs/screenshots/backtest.png) | ![The four loss limits and what actually happened](docs/screenshots/risk.png) |
| **Trades** | **Try it** |
| ![Every trade on a timeline, with the reason for each order](docs/screenshots/trades.png) | ![Switch a factor off and the backtest runs again](docs/screenshots/try-it.png) |

[docs/demo.mp4](docs/demo.mp4) is a narrated walk through the running app (a little over three minutes,
synthetic voice, with captions), recorded from the real app including a live question to Claude.

## Quick start

Needs [uv](https://docs.astral.sh/uv/), which installs Python 3.12 and the packages for you.

```bash
git clone https://github.com/Manukrish2504/fivefactor.git && cd fivefactor
uv sync                                          # install
uv run uvicorn fivefactor.api:app --port 8000    # web app at http://localhost:8000
```

| Command | What it does |
|---|---|
| `uv run python -m fivefactor today` | Print today's decision and its reason |
| `uv run python -m fivefactor report` | Rebuild `docs/BACKTEST_REPORT.md` (about a minute) |
| `uv run python -m fivefactor.tune` | Sensitivity table, design period only |
| `uv run python -m fivefactor ask` | Ask Claude about any day not yet answered |
| `uv run pytest` | Run the 33 checks |
| `uv run ruff check . && uv run ruff format --check .` | Lint and format check |

**No Claude access is needed** to run the app, the backtest or the tests: Claude's saved answers
are replayed. Only two things call Claude live, the `ask` command and the "Ask Claude to decide"
button, and both run on the Claude account of whoever is using them:

- **On your own computer** the button uses your `ANTHROPIC_API_KEY` if it is set, or
  [Claude Code](https://claude.com/claude-code) if it is installed and signed in.
- **On a hosted copy** the server has no Claude of its own. The button asks each visitor for their
  own Anthropic API key, uses it for that one question, and forgets it. It is sent in a request
  header, never stored, never logged and never echoed back.

**No network is needed either.** All data is committed in `data/` (2015 on) and `data/early/`
(2007 to 2015, for the final test). `uv run python -m fivefactor.fetch_data` downloads it again
from Yahoo Finance, Wikimedia and NSE.

## Project layout

Read it in this order. Each file is short and does one job.

| File | Job |
|---|---|
| `fivefactor/config.py` | Every setting, with the reason for its value |
| `fivefactor/data.py` | Loads the CSVs, repairs bad bars, lags late-published series |
| `fivefactor/factors.py` | The five factors, plus `insider`, the sixth we tested and left out |
| `fivefactor/engine.py` | Combines scores into a decision and writes the reason |
| `fivefactor/agent.py` | Claude as the trader: the rulebook, the blind daily state, the saved answers |
| `fivefactor/risk.py` | Position cap, monthly loss limit, drawdown breaker, kill switch |
| `fivefactor/backtest.py` | The day-by-day simulation |
| `fivefactor/metrics.py`, `report.py`, `markdown.py` | Statistics, what-if runs and the written report |
| `fivefactor/tune.py` | Sensitivity table; never reads the final test |
| `fivefactor/api.py` | Web API, with strict input checks |
| `web/app.js`, `web/js/` | The app: one file per screen, plain JavaScript, no build step |
| `tests/` | 33 checks |
| `agent-os/standards/` | The coding and backtest rules this repo follows |

### Making a small change

- **A weight or a limit:** edit its default in `config.py`, or try it first on the Try it screen.
- **A factor:** edit its function in `factors.py`. Keep the score between −1 and +1.
- **Swap a factor:** add a function, then replace its name in `FACTORS` (`config.py`),
  `_FUNCTIONS` and `FACTOR_INFO` (`factors.py`), `_PHRASES` (`engine.py`) and the `w_` field in `Config`.
- **What Claude is told:** edit `rulebook()` or `blind_state()` in `agent.py`, delete `data/agent/`
  and run `ask` again. Old answers belong to the old prompt.
- **A screen:** each one is a single file in `web/js/`. Reload the page.

Then run `uv run pytest` and `uv run python -m fivefactor report`.

## Where to find each thing the brief asks for

| The brief asks for | Where it is |
|---|---|
| Five factors, with reasons, and whether each helped | [The five factors](#the-five-factors); Today and Backtest → What helped in the app |
| A decision engine with a reason per trade | `fivefactor/engine.py`; the Trades screen |
| Entry, exit and position-size rules | [How a decision is made](#how-a-decision-is-made); `config.py` |
| Profit target and loss limits | [Risk management](#risk-management); the Risk screen |
| Backtest with costs and unseen data | [Results](#results); [docs/BACKTEST_REPORT.md](docs/BACKTEST_REPORT.md) |
| Profit by period, win rate, drawdown, results against targets | [docs/BACKTEST_REPORT.md](docs/BACKTEST_REPORT.md) |
| A self-invented or unusual-data factor | Crash attention, from Wikipedia pageviews |
| Design, limits, what was left out, AI log | [docs/ONE_PAGER.md](docs/ONE_PAGER.md) |
| A short demo | [docs/demo.mp4](docs/demo.mp4); script in [docs/DEMO.md](docs/DEMO.md) |

## Limits

- Six years cannot prove skill: the formula's likely Sharpe range on the final test, −0.32 to
  1.22, includes zero.
- It can only own the index or not. In a long decline the best it can do is sit out.
- A stop waits for the close and sells at the next open, so a trade can lose more than planned.
- Idle cash earns no interest, and today's cost rate is applied to every year.

The full list, what we left out and why, and the log of what AI got wrong along the way are in
the [one-page write-up](docs/ONE_PAGER.md).

---

Paper trading for a hackathon. Nothing here is investment advice.
