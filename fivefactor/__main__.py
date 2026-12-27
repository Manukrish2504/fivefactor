"""Command line. Run: uv run python -m fivefactor <command>

today    print the decision for the latest day in the data
report   run both backtests and write docs/BACKTEST_REPORT.md
"""

import sys
from pathlib import Path

from fivefactor.config import Config
from fivefactor.data import load_market
from fivefactor.engine import decide
from fivefactor.factors import compute_factors
from fivefactor.markdown import render_report
from fivefactor.report import build_report
from fivefactor.tune import run_grid

REPORT_PATH = Path(__file__).resolve().parent.parent / "docs" / "BACKTEST_REPORT.md"


def today() -> None:
    market = load_market()
    scores = compute_factors(market).iloc[-1]
    print(
        f"As of the close on {market.index[-1].date()} (NIFTYBEES {market['close'].iloc[-1]:.2f})"
    )
    for name, value in scores.items():
        print(f"  {name:10s} {value:+.2f}")
    for in_position in (False, True):
        decision = decide(scores.to_dict(), Config(), in_position)
        state = "If holding" if in_position else "If flat   "
        print(f"{state}: {decision.action} - {decision.reason}")


def report() -> None:
    market = load_market()
    factors = compute_factors(market)
    reports = {p: build_report(market, factors, Config(), p) for p in ("dev", "holdout")}
    REPORT_PATH.write_text(render_report(reports["dev"], reports["holdout"], run_grid()))
    print(f"Wrote {REPORT_PATH}")


if __name__ == "__main__":
    commands = {"today": today, "report": report}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]]()
