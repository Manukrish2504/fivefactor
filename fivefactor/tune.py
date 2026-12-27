"""The only parameter search in the project. It never touches the holdout.

Three threshold pairs x two risk sizes x two monthly loss limits = 12 trials. The rule
for choosing is the one version 1 used: take the best Sharpe on TRAIN (2016-07..2020-12),
then check it does not collapse on VALIDATION (2021..2022). The whole table goes in
the report so a reader can see a plateau rather than one lucky peak.

Run: uv run python -m fivefactor.tune
"""

from dataclasses import replace
from itertools import product

import pandas as pd

from fivefactor.backtest import run_backtest
from fivefactor.config import DEV_END, DEV_START, Config
from fivefactor.data import load_market
from fivefactor.factors import compute_factors
from fivefactor.metrics import full_stats

TRAIN = (DEV_START, "2020-12-31")
VALIDATION = ("2021-01-01", DEV_END)
THRESHOLDS = ((0.00, -0.20), (-0.10, -0.30), (-0.20, -0.40))
RISKS = (0.02, 0.03)
MONTHLY_LOSS_LIMITS = (0.04, 0.06)


def run_grid() -> pd.DataFrame:
    base = Config()
    market = load_market()
    factors = compute_factors(market)
    rows = []
    for (buy, sell), risk_size, loss in product(THRESHOLDS, RISKS, MONTHLY_LOSS_LIMITS):
        cfg = replace(
            base,
            buy_threshold=buy,
            sell_threshold=sell,
            risk_per_trade=risk_size,
            monthly_loss_limit=loss,
        )
        row = {
            "buy_threshold": buy,
            "sell_threshold": sell,
            "risk_per_trade": risk_size,
            "monthly_loss_limit": loss,
        }
        for label, (start, end) in (("train", TRAIN), ("val", VALIDATION)):
            stats = full_stats(
                run_backtest(market, factors, cfg, start, end),
                cfg.starting_coins,
                cfg.monthly_target,
            )
            for key in ("cagr", "sharpe", "max_drawdown", "trades"):
                row[f"{label}_{key}"] = stats[key]
        rows.append(row)
    return pd.DataFrame(rows)


if __name__ == "__main__":
    grid = run_grid()
    print(grid.round(3).to_string(index=False))
    best = grid.loc[grid["train_sharpe"].idxmax()]
    print(
        f"\nBest train Sharpe: buy {best.buy_threshold:+.2f}, sell {best.sell_threshold:+.2f}, "
        f"risk {best.risk_per_trade:.0%}, monthly loss limit {best.monthly_loss_limit:.0%} "
        f"(validation Sharpe {best.val_sharpe:.2f})"
    )
