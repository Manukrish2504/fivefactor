# FiveFactor

A five-factor trading decision system for the NIFTYBEES ETF (NIFTY 50) on NSE.
Entry for Dumroo Hackathon 2026, Problem 1 (Finance). Paper money only: all amounts are Dumroo Coins (DC).

Each day it scores five factors, combines them into one number, and says BUY, SELL, HOLD or
STAY OUT with the reason. A backtest on 10 years of daily data shows how that would have gone.

| Final test, 2009 to 2015 | Return per year | Largest drawdown |
|---|---|---|
| FiveFactor | +4.06% | -23.86% |
| Buy and hold | +17.69% | -27.89% |

**The system made money but did not beat buy and hold.** We are reporting that plainly. This is
version 3 and the fourth test run; the earlier runs, the bugs a review found, and what we changed
are in the one-pager.

## Run it

Needs [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 and the packages for you).

```bash
uv sync                                          # install
uv run uvicorn fivefactor.api:app --port 8000    # web app at http://localhost:8000
uv run python -m fivefactor today                # today's decision in the terminal
uv run python -m fivefactor report               # rebuild docs/BACKTEST_REPORT.md
uv run python -m fivefactor.tune                 # sensitivity table (design period only)
uv run pytest && uv run ruff check .             # tests and lint
```

**AI analyst (optional).** The "Ask Claude to decide" button sends the latest numbers to Claude.
Claude reviews the rules' decision with typed answers and makes its own decision: a position size
from a fixed menu, which code then holds to the same risk cap and turns into an order. It needs one of:
`ANTHROPIC_API_KEY` set in the environment, or [Claude Code](https://claude.com/claude-code)
installed and signed in. Without either, everything else works and the button says so. Claude's
decision is shown next to the rules' decision for the latest day only. It is not in the backtest.

The data is committed in `data/` (2015 on) and `data/early/` (2007 to 2015, for the final test), so everything runs offline and gives the same numbers every
time. `uv run python -m fivefactor.fetch_data` downloads it again (Yahoo Finance and Wikimedia).

## What to read

| Document | What it is |
|---|---|
| [docs/ONE_PAGER.md](docs/ONE_PAGER.md) | Design, limits, what we left out, and the AI log |
| [docs/BACKTEST_REPORT.md](docs/BACKTEST_REPORT.md) | Profit by period, win rate, drawdown, results against targets, factor tests |
| [docs/DEMO.md](docs/DEMO.md) | A three-minute walk through the web app |
| [agent-os/standards/](agent-os/standards/) | The coding and backtest rules this repo follows |

## How the code is laid out

Read it in this order; each file is short and does one job.

| File | Job |
|---|---|
| `fivefactor/config.py` | Every setting, with the reason for its value. Change behaviour here. |
| `fivefactor/data.py` | Loads the CSVs, repairs bad bars, lags late-published series |
| `fivefactor/factors.py` | The five factors, each a function returning a score from -1 to +1 |
| `fivefactor/engine.py` | Combines scores into a decision and writes the reason |
| `fivefactor/analyst.py` | Optional AI analyst: Claude reviews the decision and makes its own, inside the risk cap |
| `fivefactor/risk.py` | Position cap, monthly loss limit, drawdown breaker, kill switch |
| `fivefactor/backtest.py` | The day-by-day simulation: open, stop check, close |
| `fivefactor/metrics.py`, `report.py`, `markdown.py` | Statistics, what-if runs, and the written report |
| `fivefactor/tune.py` | Sensitivity table on the design period; never reads the final test |
| `fivefactor/api.py` | Web API; `web/` is the page it serves |
| `tests/` | 26 checks, including two that prove no factor or fill price sees the future |

## Making a small change

- **Change a weight or a limit:** edit the default in `config.py`, or use the "Try it yourself"
  panel in the web app.
- **Change a factor:** edit its function in `factors.py`. Keep the score between -1 and +1.
- **Swap a factor:** add a function, then replace its name in `FACTORS` (`config.py`),
  `_FUNCTIONS` and `FACTOR_INFO` (`factors.py`), `_PHRASES` (`engine.py`) and the `w_` field in `Config`.

Then run `uv run pytest` and `uv run python -m fivefactor report`.
