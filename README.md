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
| Tests | 31 automated checks, including proofs that no factor or fill price sees the future |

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

The whole path from raw data to a logged order, in the order the code runs it each day. Blue boxes are the factors, amber is Claude, orange is a risk limit, and navy is the order itself.

```mermaid
flowchart TB
    subgraph S1["1 · DAILY DATA — committed in data/, so results never change"]
        D1["<b>NIFTYBEES</b><br/>open, high, low, close"]
        D2["<b>India VIX</b><br/>the market's fear gauge"]
        D3["<b>USD/INR and Brent crude</b><br/>the rupee and oil"]
        D4["<b>Wikipedia pageviews</b><br/>four crash articles,<br/>used two days late"]
    end

    subgraph S2["2 · FIVE FACTORS — each scores from −1 (stay away) to +1 (own it)"]
        F1["<b>Trend</b><br/>close against its<br/>200-day average"]
        F2["<b>Pullback</b><br/>2-day RSI, inverted:<br/>a sharp dip scores high"]
        F3["<b>Calm</b><br/>VIX rank within<br/>its last year"]
        F4["<b>Macro pressure</b><br/>20-day moves in<br/>the rupee and oil"]
        F5["<b>Crash attention</b> · our own<br/>last week's reading against<br/>the 90-day normal"]
    end
    D1 --> F1
    D1 --> F2
    D2 --> F3
    D3 --> F4
    D4 --> F5

    SM["3 · SMOOTH — each score averaged over about two weeks,<br/>so one noisy day cannot flip the decision"]
    F1 --> SM
    F2 --> SM
    F3 --> SM
    F4 --> SM
    F5 --> SM

    SM --> WHO{"4 · WHO DECIDES?<br/>same scores either way"}

    subgraph FT["Fixed formula"]
        T1["Average the five scores,<br/>equal weights of 20% each"]
        T2["−0.30 or lower: hold nothing<br/>+0.10 or higher: full position<br/>in between: a proportional share"]
        T1 --> T2
    end
    subgraph CT["Claude as the trader"]
        C1["Blind state: the scores now,<br/>a week ago and a month ago.<br/>No date, no price, no ticker"]
        C2["Rulebook + blind state go to Claude.<br/>It answers 0, 25, 50, 75 or 100%,<br/>with conviction, main risk and a reason"]
        C3[("Answer saved in data/agent/<br/>4,101 days, replayed by the backtest")]
        C1 --> C2 --> C3
    end
    WHO -- "formula" --> T1
    WHO -- "Claude" --> C1

    subgraph S5["5 · POSITION SIZE — code, not the trader"]
        W["Size the trader wants"]
        CAP["Risk cap: with the stop 3 ATR away,<br/>a stop-out should cost about 3% of the account"]
        MIN["Take the smaller of the two"]
        BAND{"More than 20 points away<br/>from what is held now?<br/>(a full exit always counts)"}
        W --> MIN
        CAP --> MIN
        MIN --> BAND
    end
    T2 --> W
    C3 --> W
    D1 -. "14-day ATR" .-> CAP

    BAND -- "no" --> KEEP["Proposal: HOLD or STAY OUT"]
    BAND -- "yes" --> PROP["Proposal: BUY or SELL<br/>to the new size"]

    subgraph S6["6 · RISK LIMITS — checked at every close, for both traders"]
        G1{"Account down 20%<br/>from the starting amount?"}
        G2{"Down 12%<br/>from its peak?"}
        G3{"Down 4%<br/>this month?"}
        G4{"Close under the stop?<br/>3 ATR below the first buy"}
        G5{"Is this a BUY while switched off,<br/>cooling off or locked for the month?"}
        X1["SELL everything.<br/>Switched off until a person restarts it"]
        X2["SELL everything.<br/>Sit out 20 trading days"]
        X3["SELL everything.<br/>Wait for the next month"]
        X4["SELL everything.<br/>Wait 5 trading days"]
        X5["Buy blocked:<br/>HOLD or STAY OUT"]
        G1 -- "no" --> G2
        G2 -- "no" --> G3
        G3 -- "no" --> G4
        G4 -- "no" --> G5
        G1 -- "yes" --> X1
        G2 -- "yes" --> X2
        G3 -- "yes" --> X3
        G4 -- "yes" --> X4
        G5 -- "yes" --> X5
    end
    KEEP --> G1
    PROP --> G1

    G5 -- "no" --> OK["The proposal stands"]

    subgraph S7["7 · THE ORDER"]
        ORD["BUY · SELL · HOLD · STAY OUT<br/>with a written reason and the factor scores behind it"]
        FILL["Filled at the next day's open,<br/>0.075% cost taken off each side"]
        LOG[("Logged: every decision, every trade,<br/>the account value each day")]
        ORD --> FILL --> LOG
    end
    OK --> ORD
    X1 --> ORD
    X2 --> ORD
    X3 --> ORD
    X4 --> ORD
    X5 --> ORD

    subgraph S8["8 · WHAT YOU SEE"]
        R1["Backtest report<br/>profit by period, win rate,<br/>worst fall, results against targets"]
        R2["What-if runs<br/>each factor and rule removed in turn"]
        R3["The app<br/>Today · Backtest · Risk · Trades · Try it"]
    end
    LOG --> R1
    LOG --> R2
    LOG --> R3

    classDef data fill:#eef3ff,stroke:#0049ff,color:#0b1f4d
    classDef factor fill:#0049ff,stroke:#0033b3,color:#ffffff
    classDef claude fill:#fff3d6,stroke:#c98a00,color:#3d2a00
    classDef risk fill:#fdebe3,stroke:#bd3f0b,color:#5a1d05
    classDef order fill:#0b1f4d,stroke:#0b1f4d,color:#ffffff
    class D1,D2,D3,D4 data
    class F1,F2,F3,F4,F5 factor
    class C1,C2,C3 claude
    class G1,G2,G3,G4,G5,X1,X2,X3,X4,X5 risk
    class ORD,FILL,LOG order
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

[docs/demo.mp4](docs/demo.mp4) is a narrated walk through the running app (under four minutes,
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
| `uv run pytest` | Run the 31 checks |
| `uv run ruff check . && uv run ruff format --check .` | Lint and format check |

**No Claude access is needed** to run the app, the backtest or the tests: Claude's saved answers
are replayed. Only two things call Claude live, the `ask` command and the "Ask Claude to decide"
button. They use `ANTHROPIC_API_KEY` if it is set, or [Claude Code](https://claude.com/claude-code)
if it is installed and signed in. Without either, the button says so and everything else works.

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
| `tests/` | 31 checks |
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
