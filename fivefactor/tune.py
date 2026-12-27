"""Sensitivity check on the design period. It never touches the final test.

The default settings were written down first. This table then changes one setting at
a time and re-runs the backtest on three separate stretches of the design period. It
is here to show a plateau: if the result only held at the default, the default would
be a lucky peak. No setting was changed because of this table.

Run: uv run python -m fivefactor.tune
"""

from dataclasses import replace

import pandas as pd

from fivefactor.backtest import run_backtest
from fivefactor.config import DEV_END, DEV_START, Config
from fivefactor.metrics import full_stats
from fivefactor.report import period_data

STRETCHES = {
    "2016-20": (DEV_START, "2020-12-31"),
    "2021-22": ("2021-01-01", "2022-12-31"),
    "2023-26": ("2023-01-01", DEV_END),
}
CHANGES: list[tuple[str, dict]] = [
    ("default", {}),
    ("smooth over 5 days", {"smooth_days": 5}),
    ("smooth over 20 days", {"smooth_days": 20}),
    ("rebalance band 10%", {"rebalance_band": 0.10}),
    ("rebalance band 30%", {"rebalance_band": 0.30}),
    ("full at +0.30", {"full_score": 0.30}),
    ("full at 0.00", {"full_score": 0.00}),
    ("out at -0.50, full at 0.00", {"out_score": -0.50, "full_score": 0.00}),
    ("out at -0.20", {"out_score": -0.20}),
    ("risk 2% per trade", {"risk_per_trade": 0.02}),
    ("risk 4% per trade", {"risk_per_trade": 0.04}),
    ("stop at 2 ATR, risk 2%", {"stop_atr": 2.0, "risk_per_trade": 0.02}),
    ("stop at 4 ATR, risk 4%", {"stop_atr": 4.0, "risk_per_trade": 0.04}),
    ("no wait after a stop-out", {"reentry_wait_days": 0}),
    ("wait 10 days after a stop-out", {"reentry_wait_days": 10}),
    ("monthly loss limit 6%", {"monthly_loss_limit": 0.06}),
]


def run_grid() -> pd.DataFrame:
    market, factors = period_data("dev")
    rows = []
    for name, change in CHANGES:
        cfg = replace(Config(), **change)
        row = {"change": name}
        for label, (start, end) in STRETCHES.items():
            stats = full_stats(
                run_backtest(market, factors, cfg, start, end),
                cfg.starting_coins,
                cfg.monthly_target,
            )
            row[f"{label} return"] = stats["cagr"]
            row[f"{label} sharpe"] = stats["sharpe"]
        rows.append(row)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    print(run_grid().round(3).to_string(index=False))
