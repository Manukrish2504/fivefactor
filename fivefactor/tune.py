"""The only parameter search in the project. It never touches the holdout.

Three stop distances x three threshold pairs = 9 trials. The rule for choosing was
written down before the grid ran: take the best Sharpe on TRAIN (2016-07..2020-12),
then check it does not collapse on VALIDATION (2021..2022). The whole table goes in
the report so a reader can see a plateau rather than one lucky peak.

Run: uv run python -m fivefactor.tune
"""

from dataclasses import replace

import pandas as pd

from fivefactor.backtest import run_backtest
from fivefactor.config import DEV_END, DEV_START, Config
from fivefactor.data import load_market
from fivefactor.factors import compute_factors
from fivefactor.metrics import full_stats

TRAIN = (DEV_START, "2020-12-31")
VALIDATION = ("2021-01-01", DEV_END)
STOPS = (2.5, 3.0, 4.0)
THRESHOLDS = ((0.10, -0.10), (0.05, -0.15), (0.00, -0.20))


def run_grid() -> pd.DataFrame:
    base = Config()
    market = load_market()
    factors = compute_factors(market)
    rows = []
    for stop in STOPS:
        for buy, sell in THRESHOLDS:
            cfg = replace(base, stop_atr=stop, buy_threshold=buy, sell_threshold=sell)
            row = {"stop_atr": stop, "buy_threshold": buy, "sell_threshold": sell}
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
        f"\nBest train Sharpe: stop {best.stop_atr} ATR, buy {best.buy_threshold:+.2f}, "
        f"sell {best.sell_threshold:+.2f} (validation Sharpe {best.val_sharpe:.2f})"
    )
