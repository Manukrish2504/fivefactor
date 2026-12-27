"""Build the full backtest report for one period as plain data (dicts and lists).

The same report feeds the web UI (as JSON) and docs/BACKTEST_REPORT.md.
"""

import math
from dataclasses import asdict, replace

import numpy as np
import pandas as pd

from fivefactor import metrics
from fivefactor.backtest import BacktestResult, run_backtest
from fivefactor.config import DEV_END, DEV_START, FACTORS, HOLDOUT_END, HOLDOUT_START, Config

PERIODS = {
    "dev": (DEV_START, DEV_END, "Development (rules were designed here)"),
    "holdout": (HOLDOUT_START, HOLDOUT_END, "Holdout (never used to choose a rule or a setting)"),
}
_ROW_KEYS = ("cagr", "sharpe", "max_drawdown", "trades", "exposure", "total_return")


def plain(value):
    """Convert numpy/pandas values to built-in types so the report is valid JSON."""
    if isinstance(value, dict):
        return {str(k): plain(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [plain(v) for v in value]
    if isinstance(value, (bool, str)) or value is None:
        return value
    if isinstance(value, (int, np.integer)):
        return int(value)
    number = float(value)
    return number if math.isfinite(number) else None


def _row(name: str, stats: dict, note: str = "") -> dict:
    return {"name": name, "note": note, **{k: stats.get(k) for k in _ROW_KEYS}}


def _only(cfg: Config, keep: str) -> Config:
    return replace(cfg, **{f"w_{f}": (1.0 if f == keep else 0.0) for f in FACTORS})


def variants(cfg: Config) -> list[tuple[str, str, Config]]:
    """Every what-if run in the report: (group, name, config).

    Dropping a factor sets its weight to zero; the engine re-normalises the remaining
    weights, so the buy/sell thresholds keep the same meaning.
    """
    out = []
    for f in FACTORS:
        out.append(("Leave one factor out", f"without {f}", replace(cfg, **{f"w_{f}": 0.0})))
    for f in FACTORS:
        out.append(("One factor alone", f"{f} only", _only(cfg, f)))
    out += [
        (
            "Risk rules",
            "stop trading once the monthly target is hit (version 1 rule)",
            replace(cfg, lock_after_target=True),
        ),
        (
            "Risk rules",
            "risk 3% per trade instead of 2%",
            replace(cfg, risk_per_trade=0.03),
        ),
        (
            "Risk rules",
            "no loss limits or breaker",
            replace(cfg, monthly_loss_limit=1.0, drawdown_breaker=1.0, max_total_loss=1.0),
        ),
        (
            "Risk rules",
            "half the risk per trade",
            replace(cfg, risk_per_trade=cfg.risk_per_trade / 2),
        ),
        ("Trading costs", "zero costs", replace(cfg, cost_per_side=0.0)),
        (
            "Trading costs",
            "double costs (30 bps round trip)",
            replace(cfg, cost_per_side=cfg.cost_per_side * 2),
        ),
    ]
    return out


def _stats(result: BacktestResult, cfg: Config) -> dict:
    return metrics.full_stats(result, cfg.starting_coins, cfg.monthly_target)


def build_report(
    market: pd.DataFrame, factors: pd.DataFrame, cfg: Config, period: str, what_ifs: bool = True
) -> dict:
    start, end, label = PERIODS[period]
    result = run_backtest(market, factors, cfg, start, end)
    stats = _stats(result, cfg)
    bench = metrics.buy_and_hold(market, start, end, cfg.starting_coins, cfg.cost_per_side)
    bench_stats = metrics.summary(bench, cfg.starting_coins)
    matched = metrics.constant_exposure(bench, cfg.starting_coins, stats["exposure"])
    matched_stats = metrics.summary(matched, cfg.starting_coins)

    monthly = metrics.period_returns(result.equity, cfg.starting_coins, "ME")
    yearly = metrics.period_returns(result.equity, cfg.starting_coins, "YE")
    bench_yearly = metrics.period_returns(bench, cfg.starting_coins, "YE")
    low, high = metrics.bootstrap_sharpe_interval(result.equity, cfg.starting_coins)

    comparison = [
        _row("5-factor system", stats),
        _row("Buy and hold NIFTYBEES", {**bench_stats, "exposure": 1.0, "trades": 1}),
        _row(
            "Buy and hold at same exposure",
            {**matched_stats, "exposure": stats["exposure"]},
            "holds the system's average exposure every day, rebalanced free; no timing",
        ),
    ]
    what_if_rows = []
    if what_ifs:
        for group, name, variant in variants(cfg):
            s = _stats(run_backtest(market, factors, variant, start, end), variant)
            what_if_rows.append(
                {"group": group, **_row(name, s), "sharpe_change": s["sharpe"] - stats["sharpe"]}
            )

    dd = metrics.drawdown(result.equity)
    log = result.decisions
    return plain(
        {
            "period": {"key": period, "start": start, "end": end, "label": label},
            "config": asdict(cfg),
            "stats": stats,
            "sharpe_interval": [low, high],
            "comparison": comparison,
            "what_ifs": what_if_rows,
            "factor_correlation": factors.loc[start:end].corr(method="spearman").round(2).to_dict(),
            "monthly": [
                {
                    "month": m.strftime("%Y-%m"),
                    "ret": r,
                    "hit_target": bool(r >= cfg.monthly_target),
                }
                for m, r in monthly.items()
            ],
            "yearly": [
                {"year": int(y.year), "ret": r, "benchmark": float(bench_yearly.get(y, 0.0))}
                for y, r in yearly.items()
            ],
            "curve": [
                {
                    "date": d.strftime("%Y-%m-%d"),
                    "equity": round(e, 2),
                    "benchmark": round(b, 2),
                    "drawdown": round(x, 5),
                    "exposure": round(p, 4),
                }
                for d, e, b, x, p in zip(
                    log.index, result.equity, bench, dd, result.exposure, strict=True
                )
            ],
            "decisions": [
                {
                    "date": d.strftime("%Y-%m-%d"),
                    "action": r.action,
                    "score": round(r.score, 4),
                    "reason": r.reason,
                    "close": round(r.close, 2),
                    "contributions": {f: round(getattr(r, f), 4) for f in FACTORS},
                }
                for d, r in zip(log.index, log.itertuples(), strict=True)
            ],
            "trades": [asdict(t) for t in result.trades],
        }
    )
