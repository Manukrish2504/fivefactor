# FiveFactor

A five-factor trading decision system for the NIFTYBEES ETF (NIFTY 50) on NSE.
Entry for Dumroo Hackathon 2026, Problem 1 (Finance). Paper money only: all amounts are Dumroo Coins (DC).

Each day it scores five factors, combines them into one number, and says BUY, SELL, HOLD or
STAY OUT with the reason. A backtest on 10 years of daily data shows how that would have gone.

| Holdout, 2023 to 2026 | Return per year | Largest drawdown |
|---|---|---|
| FiveFactor | +1.61% | -13.25% |
| Buy and hold | +9.87% | -15.23% |

**The system did not beat buy and hold.** We are reporting that plainly. An independent review
found a look-ahead bug after our first holdout run (+5.03% a year); the corrected run gave
+0.38%. We then redesigned on development data only, and the third holdout run is the one above. What happened, and what we learned, is in the one-pager.

## Run it

Needs [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 and the packages for you).

```bash
uv sync                                          # install
uv run uvicorn fivefactor.api:app --port 8000    # web app at http://localhost:8000
uv run python -m fivefactor today                # today's decision in the terminal
uv run python -m fivefactor report               # rebuild docs/BACKTEST_REPORT.md
uv run python -m fivefactor.tune                 # the 9-run parameter grid (dev data only)
uv run pytest && uv run ruff check .             # tests and lint
```

The data is committed in `data/`, so everything runs offline and gives the same numbers every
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
| `fivefactor/risk.py` | Position size, trailing stop, monthly target, loss limits, kill switch |
| `fivefactor/backtest.py` | The day-by-day simulation: open, stop check, close |
| `fivefactor/metrics.py`, `report.py`, `markdown.py` | Statistics, what-if runs, and the written report |
| `fivefactor/tune.py` | The only parameter search; never reads the holdout |
| `fivefactor/api.py` | Web API; `web/` is the page it serves |
| `tests/` | 24 checks, including two that prove no factor or fill price sees the future |

## Making a small change

- **Change a weight or a limit:** edit the default in `config.py`, or use the "Try it yourself"
  panel in the web app.
- **Change a factor:** edit its function in `factors.py`. Keep the score between -1 and +1.
- **Swap a factor:** add a function, then replace its name in `FACTORS` (`config.py`),
  `_FUNCTIONS` and `FACTOR_INFO` (`factors.py`), `_PHRASES` (`engine.py`) and the `w_` field in `Config`.

Then run `uv run pytest` and `uv run python -m fivefactor report`.
