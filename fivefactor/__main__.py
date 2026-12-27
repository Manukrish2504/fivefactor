"""Command line. Run: uv run python -m fivefactor <command>

today    print the decision for the latest day in the data
report   run both backtests and write docs/BACKTEST_REPORT.md
"""

import sys
from pathlib import Path

from fivefactor.config import Config
from fivefactor.engine import decide, smoothed
from fivefactor.factors import atr
from fivefactor.markdown import render_report
from fivefactor.report import build_report, period_data
from fivefactor.risk import exposure_cap
from fivefactor.tune import run_grid

REPORT_PATH = Path(__file__).resolve().parent.parent / "docs" / "BACKTEST_REPORT.md"


def today() -> None:
    cfg = Config()
    market, factors = period_data("dev")
    scores = smoothed(factors, cfg).iloc[-1]
    close = market["close"].iloc[-1]
    cap = exposure_cap(close, atr(market, cfg.atr_days).iloc[-1], cfg)
    print(f"As of the close on {market.index[-1].date()} (NIFTYBEES {close:.2f})")
    for name, value in scores.items():
        print(f"  {name:10s} {value:+.2f}")
    for held in (0.0, 0.5):
        decision = decide(scores.to_dict(), cfg, held, cap)
        print(f"If {held:.0%} invested: {decision.action} - {decision.reason}")


def report() -> None:
    reports = {p: build_report(Config(), p) for p in ("dev", "holdout")}
    REPORT_PATH.write_text(render_report(reports["dev"], reports["holdout"], run_grid()))
    print(f"Wrote {REPORT_PATH}")


if __name__ == "__main__":
    commands = {"today": today, "report": report}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]]()
