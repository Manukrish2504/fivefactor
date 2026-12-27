"""Performance statistics for an equity curve and its trades."""

import numpy as np
import pandas as pd

from fivefactor.backtest import BacktestResult

YEAR = 252


def drawdown(equity: pd.Series) -> pd.Series:
    """How far below its running peak the account is, as a positive fraction."""
    return 1 - equity / equity.cummax()


def summary(equity: pd.Series, start_value: float) -> dict[str, float]:
    """Return and risk statistics for a daily equity curve that began at `start_value`."""
    daily = equity.pct_change()
    daily.iloc[0] = equity.iloc[0] / start_value - 1
    years = max((equity.index[-1] - equity.index[0]).days, 1) / 365.25  # calendar time
    cagr = (equity.iloc[-1] / start_value) ** (1 / years) - 1
    vol = daily.std() * np.sqrt(YEAR)
    downside = np.sqrt((daily.clip(upper=0) ** 2).mean() * YEAR)  # downside deviation about 0
    max_dd = drawdown(pd.concat([pd.Series([start_value]), equity])).max()
    return {
        "total_return": equity.iloc[-1] / start_value - 1,
        "cagr": cagr,
        "volatility": vol,
        "sharpe": daily.mean() * YEAR / vol if vol > 0 else 0.0,  # zero risk-free rate
        "sortino": daily.mean() * YEAR / downside if downside > 0 else 0.0,
        "max_drawdown": max_dd,
        "calmar": cagr / max_dd if max_dd > 0 else 0.0,
    }


def trade_stats(trades: pd.DataFrame) -> dict[str, float]:
    if trades.empty:
        return {"trades": 0}
    wins, losses = trades[trades["pnl"] > 0], trades[trades["pnl"] <= 0]
    gross_loss = -losses["pnl"].sum()
    return {
        "trades": len(trades),
        "win_rate": len(wins) / len(trades),
        "profit_factor": wins["pnl"].sum() / gross_loss if gross_loss > 0 else float("inf"),
        "avg_win_pct": wins["pnl_pct_equity"].mean() if len(wins) else 0.0,
        "avg_loss_pct": losses["pnl_pct_equity"].mean() if len(losses) else 0.0,
        "worst_trade_pct": trades["pnl_pct_equity"].min(),
        "best_trade_pct": trades["pnl_pct_equity"].max(),
        "avg_days_held": trades["days_held"].mean(),
        "total_costs": trades["costs"].sum(),
    }


def period_returns(equity: pd.Series, start_value: float, freq: str) -> pd.Series:
    """Return per calendar period. freq: 'ME' for months, 'YE' for years."""
    ends = equity.resample(freq).last().dropna()
    starts = ends.shift(1).fillna(start_value)
    return ends / starts - 1


def full_stats(result: BacktestResult, start_value: float, monthly_target: float) -> dict:
    """Everything the report shows for one backtest run."""
    monthly = period_returns(result.equity, start_value, "ME")
    return {
        **summary(result.equity, start_value),
        **trade_stats(result.trades_frame()),
        "exposure": result.exposure.mean(),
        "orders": int(result.decisions["action"].isin(["BUY", "SELL"]).sum()),
        "months": len(monthly),
        "months_hit_target": int((monthly >= monthly_target).sum()),
        "months_positive": int((monthly > 0).sum()),
        "avg_month": monthly.mean(),
        "worst_month": monthly.min(),
        "best_month": monthly.max(),
    }


def buy_and_hold(
    market: pd.DataFrame, start: str, end: str, coins: float, cost: float
) -> pd.Series:
    """Benchmark: put everything in at the first open, pay the cost once, never sell."""
    bars = market.loc[start:end]
    shares = coins / (bars["open"].iloc[0] * (1 + cost))
    return shares * bars["close"]


def constant_exposure(benchmark: pd.Series, start_value: float, exposure: float) -> pd.Series:
    """Benchmark: hold a fixed share of equity in the ETF, rebalanced daily at no cost.

    Same average exposure as the strategy but no timing, so it shows what the
    decisions themselves add. Free rebalancing flatters it slightly.
    """
    daily = benchmark.pct_change()
    daily.iloc[0] = benchmark.iloc[0] / start_value - 1
    return start_value * (1 + exposure * daily).cumprod()


def bootstrap_sharpe_interval(
    equity: pd.Series, start_value: float, block: int = 20, draws: int = 2000, seed: int = 7
) -> tuple[float, float]:
    """90% interval for the Sharpe ratio by resampling 20-day blocks of daily returns.

    Blocks keep volatility clustering intact. A wide interval means the period is too
    short to tell skill from luck.
    """
    daily = equity.pct_change().to_numpy(copy=True)
    daily[0] = equity.iloc[0] / start_value - 1
    rng = np.random.default_rng(seed)
    n_blocks = len(daily) // block + 1
    sharpes = []
    for _ in range(draws):
        starts = rng.integers(0, len(daily) - block, n_blocks)
        sample = np.concatenate([daily[s : s + block] for s in starts])[: len(daily)]
        sd = sample.std()
        sharpes.append(sample.mean() / sd * np.sqrt(YEAR) if sd > 0 else 0.0)
    low, high = np.percentile(sharpes, [5, 95])
    return float(low), float(high)
