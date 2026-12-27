# FiveFactor

A five-factor trading decision system for the NIFTYBEES ETF (NIFTY 50) on NSE.
Entry for Dumroo Hackathon 2026, Problem 1 (Finance). Paper money only: all amounts are Dumroo Coins (DC).

Each day it scores five factors and says BUY, SELL, HOLD or STAY OUT with the reason. Two traders
can make that call from the same scores, inside the same risk limits:

- **Claude as the trader.** Claude reads the rulebook and the day's scores and picks the position
  size. It is shown scores only (no date, price or ticker), so it can be backtested without it
  remembering what happened next. Its answers are saved in `data/agent/`.
- **The fixed formula.** The average score maps straight to a position size. No AI.

Code, not Claude, enforces every risk rule. A backtest on 10 years of daily data, plus a final
test on older data, shows how each would have gone.

| Final test, 2009 to 2015 | Return per year | Largest drawdown |
|---|---|---|
| Fixed formula | +4.08% | -22.70% |
| Claude as the trader | +3.81% | -23.30% |
| Buy and hold | +17.69% | -27.89% |

**Both made money, neither beat buy and hold, and Claude matched the formula without beating it.**
We are reporting that plainly. These figures are a second look at the final test: the first, blind
runs gave +4.06% (formula) and +0.42% (Claude), and showed that an intraday stop sold into a flash
crash. Version 4 changed that one rule. This is the sixth test run; the earlier runs, the bugs a review found, and what we changed
are in the one-pager.

**Watch it:** [docs/demo.mp4](docs/demo.mp4) is a two-minute walk through the running app, with captions and
no sound. It was recorded from the real app, including a live question to Claude.

| Today | Claude, asked live |
|---|---|
| ![Today's decision, the account as 100 dots, and the five factor scores](docs/screenshots/today.png) | ![Claude's live answer, its reason, and exactly what it was sent](docs/screenshots/ask-claude.png) |
| **Backtest** | **Risk** |
| ![Account value against holding the index on the final test](docs/screenshots/backtest.png) | ![The four loss limits and what actually happened](docs/screenshots/risk.png) |
| **Trades** | **Try it** |
| ![Every trade on a timeline, with the reason for each order](docs/screenshots/trades.png) | ![Switch a factor off and the backtest runs again](docs/screenshots/try-it.png) |

## Run it

Needs [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 and the packages for you).

```bash
uv sync                                          # install
uv run uvicorn fivefactor.api:app --port 8000    # web app at http://localhost:8000
uv run python -m fivefactor today                # today's decision in the terminal
uv run python -m fivefactor report               # rebuild docs/BACKTEST_REPORT.md
uv run python -m fivefactor.tune                 # sensitivity table (design period only)
uv run python -m fivefactor ask                  # ask Claude about any day not yet answered
uv run pytest && uv run ruff check .             # tests and lint
```

**You do not need Claude access to run anything above except `ask`.** The backtest replays
Claude's saved answers. Two things call Claude live: the `ask` command and the "Ask Claude to
decide" button on the page. They need one of: `ANTHROPIC_API_KEY` set in the environment, or
[Claude Code](https://claude.com/claude-code) installed and signed in. Without either, the
button says so and everything else works.

The data is committed in `data/` (2015 on) and `data/early/` (2007 to 2015, for the final test), so everything runs offline and gives the same numbers every
time. `uv run python -m fivefactor.fetch_data` downloads it again (Yahoo Finance and Wikimedia).

## What to read

| Document | What it is |
|---|---|
| [docs/ONE_PAGER.md](docs/ONE_PAGER.md) | Design, limits, what we left out, and the AI log |
| [docs/BACKTEST_REPORT.md](docs/BACKTEST_REPORT.md) | Profit by period, win rate, drawdown, results against targets, factor tests |
| [docs/demo.mp4](docs/demo.mp4) | Two-minute captioned video of the app |
| [docs/DEMO.md](docs/DEMO.md) | The script for a three-minute live demo |
| [agent-os/standards/](agent-os/standards/) | The coding and backtest rules this repo follows |

## How the code is laid out

Read it in this order; each file is short and does one job.

| File | Job |
|---|---|
| `fivefactor/config.py` | Every setting, with the reason for its value. Change behaviour here. |
| `fivefactor/data.py` | Loads the CSVs, repairs bad bars, lags late-published series |
| `fivefactor/factors.py` | The five factors, each a function returning a score from -1 to +1, plus `insider`, a sixth we tested and left out |
| `fivefactor/engine.py` | Combines scores into a decision and writes the reason |
| `fivefactor/agent.py` | Claude as the trader: the rulebook prompt, the blind daily state, the saved answers |
| `fivefactor/risk.py` | Position cap, monthly loss limit, drawdown breaker, kill switch |
| `fivefactor/backtest.py` | The day-by-day simulation: open, stop check, close |
| `fivefactor/metrics.py`, `report.py`, `markdown.py` | Statistics, what-if runs, and the written report |
| `fivefactor/tune.py` | Sensitivity table on the design period; never reads the final test |
| `fivefactor/api.py` | Web API; `web/` is the page it serves |
| `web/app.js` | Loads the data once and draws one of five screens |
| `web/js/` | One file per screen (`today`, `backtest`, `risk`, `trades`, `tryit`), plus the chart and small helpers. Plain JavaScript, no build step. |
| `tests/` | 31 checks, including two that prove no factor or fill price sees the future |

## Making a small change

- **Change a weight or a limit:** edit the default in `config.py`, or use the "Try it"
  screen in the web app.
- **Change what Claude is told:** edit `rulebook()` or `blind_state()` in `agent.py`, delete
  `data/agent/`, and run `ask` again. Old answers belong to the old prompt.
- **Change a factor:** edit its function in `factors.py`. Keep the score between -1 and +1.
- **Swap a factor:** add a function, then replace its name in `FACTORS` (`config.py`),
  `_FUNCTIONS` and `FACTOR_INFO` (`factors.py`), `_PHRASES` (`engine.py`) and the `w_` field in `Config`.

- **Change a screen:** each screen is one file in `web/js/`; reload the page, there is no build step.

Then run `uv run pytest` and `uv run python -m fivefactor report`.
