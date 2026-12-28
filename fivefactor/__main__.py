"""Command line. Run: uv run python -m fivefactor <command>

today    print the decision for the latest day in the data
report   run both backtests and write docs/BACKTEST_REPORT.md
ask      ask Claude for its decision on every day not yet answered (saved in data/agent/)
"""

import sys
from pathlib import Path

from fivefactor.agent import fill_calls, load_calls
from fivefactor.config import Config
from fivefactor.engine import decide, smoothed
from fivefactor.factors import atr
from fivefactor.markdown import render_report
from fivefactor.report import (
    PERIODS,
    build_report,
    luck_test,
    period_config,
    period_data,
    start_dates,
)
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
    periods = ("dev", "holdout")
    reports = {p: build_report(Config(), p) for p in periods}
    claude = None
    if all(load_calls(p) is not None for p in periods):
        claude = {p: build_report(Config(), p, trader="claude") for p in periods}
    traders = ("rules", "claude") if claude else ("rules",)
    luck = {(p, t): luck_test(p, t) for p in ("holdout", "dev") for t in traders}
    text = render_report(
        reports["dev"], reports["holdout"], run_grid(), claude, luck, start_dates()
    )
    REPORT_PATH.write_text(text)
    print(f"Wrote {REPORT_PATH}")


def ask() -> None:
    for period in ("holdout", "dev"):
        cfg = period_config(Config(), period)
        market, factors = period_data(period)
        start, end, _ = PERIODS[period]
        missing = fill_calls(period, smoothed(factors, cfg), market.loc[start:end].index, cfg)
        print(f"{period}: {missing} days still without an answer")


if __name__ == "__main__":
    commands = {"today": today, "report": report, "ask": ask}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit(__doc__)
    commands[sys.argv[1]]()
