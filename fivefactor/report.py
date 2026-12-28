"""Build the full backtest report for one period as plain data (dicts and lists).

The same report feeds the web UI (as JSON) and docs/BACKTEST_REPORT.md.
"""

import math
from dataclasses import asdict, replace
from functools import lru_cache

import numpy as np
import pandas as pd

from fivefactor import metrics
from fivefactor.agent import load_calls
from fivefactor.backtest import BacktestResult, run_backtest
from fivefactor.config import DEV_END, DEV_START, FACTORS, HOLDOUT_END, HOLDOUT_START, Config
from fivefactor.data import load_market
from fivefactor.engine import target_exposure
from fivefactor.factors import compute_factors, insider

PERIODS = {
    "dev": (DEV_START, DEV_END, "Design period (every rule was chosen here)"),
    "holdout": (HOLDOUT_START, HOLDOUT_END, "Final test (older data, run once)"),
}
NO_WIKI = "no Wikipedia data before 2015"
NO_INSIDER = "no insider register before 2015"
CANDIDATE = "Candidate factor: insider buying"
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
            "stop fires on any intraday touch (rule up to version 3)",
            replace(cfg, stop_on_close=False),
        ),
        ("Risk rules", "no stop-loss", replace(cfg, stop_atr=10.0, risk_per_trade=0.05)),
        (
            "Decision engine",
            "act on the raw daily score (no smoothing)",
            replace(cfg, smooth_days=1),
        ),
        (
            "Decision engine",
            "all in or all out (no graded size)",
            replace(cfg, full_score=cfg.out_score + 0.01, rebalance_band=0.5),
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
    return metrics.full_stats(result, cfg.starting_cash, cfg.monthly_target)


@lru_cache(maxsize=2)
def period_data(period: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Market table and factor scores for a period. The final test uses the early data."""
    market = load_market(early=period == "holdout")
    return market, compute_factors(market)


def gap_split(log: pd.DataFrame, cfg: Config) -> dict:
    """Why the formula made less than the index: it held less, or held it on the wrong days.

    Each day, the share of the account not invested is credited to one cause, in this order:
    the score asked for less; the position-size rule allowed less; a loss limit or stop-out
    wait forbade buying; the order was still waiting (rebalance band, fill at the next open).
    `holding_less` is what keeping that share out on average days would have cost.
    `timing` is the rest: negative means that share was out on better-than-average days.
    Figures are points of index return per year, before costs.
    """
    move = log["close"].pct_change().shift(-1).fillna(0.0)  # the index over the next day
    years = len(log) / 252
    out = 1 - log["exposure"]
    asked = log["score"].map(lambda score: target_exposure(score, cfg))
    by_score = np.minimum(out, 1 - asked)
    by_size = np.minimum(out - by_score, (asked - log["size_cap"]).clip(lower=0))
    rest = out - by_score - by_size
    causes = {
        "The score asked for less": by_score,
        "The position-size rule allowed less": by_size,
        "A loss limit or stop-out wait": rest.where(log["locked"], 0.0),
        "Orders waiting (band, next-open fill)": rest.where(~log["locked"], 0.0),
    }
    rows = []
    for cause, share in causes.items():
        cost = -(share * move).sum() / years  # negative: return given up
        holding_less = -share.mean() * move.sum() / years
        rows.append(
            {
                "cause": cause,
                "kept_out": share.mean(),
                "holding_less": holding_less,
                "timing": cost - holding_less,
            }
        )
    return plain(
        {
            "index": move.sum() / years,
            "kept": (log["exposure"] * move).sum() / years,
            "rows": rows,
        }
    )


def start_dates(
    starts: tuple[str, ...] = (
        "2009-04-01",
        "2010-01-01",
        "2011-01-01",
        "2012-01-01",
        "2013-01-01",
    ),
) -> list[dict]:
    """Does the final test depend on the day it starts? The frozen formula, from later starts."""
    _, end, _ = PERIODS["holdout"]
    cfg = period_config(Config(), "holdout")
    market, factors = period_data("holdout")
    rows = []
    for start in starts:
        stats = _stats(run_backtest(market, factors, cfg, start, end), cfg)
        bench = metrics.buy_and_hold(market, start, end, cfg.starting_cash, cfg.cost_per_side)
        same = metrics.constant_exposure(bench, cfg.starting_cash, stats["exposure"])
        rows.append(
            {
                "start": start,
                "system": stats,
                "same_exposure": metrics.summary(same, cfg.starting_cash),
                "index": metrics.summary(bench, cfg.starting_cash),
            }
        )
    return plain(rows)


def period_config(cfg: Config, period: str) -> Config:
    """The final test has no data for the attention factor: take it out, do not score it 0."""
    return replace(cfg, w_attention=0.0) if period == "holdout" else cfg


def luck_test(period: str, trader: str, runs: int = 200, block: int = 21, seed: int = 0) -> dict:
    """Was the timing skill or luck? Shuffle WHEN the trader held its views, and re-run.

    The trader's inputs (factor scores for the formula, saved answers for Claude) are cut
    into blocks of about a month and the blocks are put in random order. Each shuffled run
    keeps the same views, held for the same number of days, but at the wrong times. If the
    real order does not beat most shuffled orders, the timing added nothing.
    """
    start, end, _ = PERIODS[period]
    cfg = period_config(Config(), period)
    market, factors = period_data(period)
    calls = load_calls(period) if trader == "claude" else None
    views = factors if calls is None else calls  # the table whose rows get shuffled
    days = views.loc[start:end].index
    rng = np.random.default_rng(seed)

    def cagr(shuffled: pd.DataFrame) -> float:
        args = (
            (shuffled, cfg, start, end) if calls is None else (factors, cfg, start, end, shuffled)
        )
        return _stats(run_backtest(market, *args), cfg)["cagr"]

    results = []
    for _ in range(runs):
        blocks = np.array_split(np.arange(len(days)), max(1, len(days) // block))
        order = np.concatenate([blocks[i] for i in rng.permutation(len(blocks))])
        shuffled = views.copy()
        shuffled.loc[days] = views.loc[days].to_numpy()[order]
        results.append(cagr(shuffled))
    real = cagr(views)
    return plain(
        {
            "runs": runs,
            "real": real,
            "beaten": sum(real > r for r in results),
            "median": float(np.median(results)),
            "low": min(results),
            "high": max(results),
        }
    )


TRADERS = {"rules": "5-factor system (fixed formula)", "claude": "Claude as the trader"}


def build_report(cfg: Config, period: str, what_ifs: bool = True, trader: str = "rules") -> dict:
    """The report for one period and one trader: the fixed formula, or Claude's saved answers.

    Both traders use the same factors, the same risk rules and the same costs. The other
    trader's result is added to the comparison table when Claude's answers exist.
    """
    start, end, label = PERIODS[period]
    market, factors = period_data(period)
    no_wiki = period == "holdout"
    cfg = period_config(cfg, period)
    calls = load_calls(period)
    if trader == "claude" and calls is None:
        raise ValueError("Claude has not been asked about this period yet")
    runs = {"rules": run_backtest(market, factors, cfg, start, end)}
    if calls is not None:
        runs["claude"] = run_backtest(market, factors, cfg, start, end, calls)
    result = runs[trader]
    what_ifs = what_ifs and trader == "rules"  # the what-ifs change the formula's settings
    stats = _stats(result, cfg)
    bench = metrics.buy_and_hold(market, start, end, cfg.starting_cash, cfg.cost_per_side)
    bench_stats = metrics.summary(bench, cfg.starting_cash)
    matched = metrics.constant_exposure(bench, cfg.starting_cash, stats["exposure"])
    matched_stats = metrics.summary(matched, cfg.starting_cash)

    monthly = metrics.period_returns(result.equity, cfg.starting_cash, "ME")
    yearly = metrics.period_returns(result.equity, cfg.starting_cash, "YE")
    bench_yearly = metrics.period_returns(bench, cfg.starting_cash, "YE")
    low, high = metrics.bootstrap_sharpe_interval(result.equity, cfg.starting_cash)

    comparison = [
        _row(TRADERS[trader], stats),
        _row("Buy and hold", {**bench_stats, "exposure": 1.0, "trades": 1}),
        _row(
            "Buy and hold at same exposure",
            {**matched_stats, "exposure": stats["exposure"]},
            "holds the system's average exposure every day, rebalanced free; no timing",
        ),
    ]
    comparison += [
        _row(TRADERS[other], _stats(run, cfg), "same factors, risk rules and costs")
        for other, run in runs.items()
        if other != trader
    ]
    what_if_rows = []
    if what_ifs:
        for group, name, variant in variants(cfg):
            if no_wiki and "attention" in name:
                blank = dict.fromkeys(_ROW_KEYS, 0.0)
                what_if_rows.append(
                    {"group": group, **_row(name, blank, NO_WIKI), "sharpe_change": 0.0}
                )
                continue
            s = _stats(run_backtest(market, factors, variant, start, end), variant)
            what_if_rows.append(
                {"group": group, **_row(name, s), "sharpe_change": s["sharpe"] - stats["sharpe"]}
            )

        # The sixth factor we tested: give it each factor's seat in turn. Same rules, same weights.
        candidate = insider(market).fillna(0.0)
        for f in FACTORS:
            name = f"insider buying in place of {f}"
            if no_wiki:
                blank = {
                    "group": CANDIDATE,
                    **_row(name, dict.fromkeys(_ROW_KEYS, 0.0), NO_INSIDER),
                }
                what_if_rows.append({**blank, "sharpe_change": 0.0})
                continue
            s = _stats(run_backtest(market, factors.assign(**{f: candidate}), cfg, start, end), cfg)
            what_if_rows.append(
                {
                    "group": CANDIDATE,
                    **_row(name, s),
                    "sharpe_change": s["sharpe"] - stats["sharpe"],
                }
            )

    dd = metrics.drawdown(result.equity)
    log = result.decisions
    return plain(
        {
            "period": {"key": period, "start": start, "end": end, "label": label},
            "trader": trader,
            "days_claude_answered": 0 if calls is None else int(calls.loc[start:end].shape[0]),
            "config": asdict(cfg),
            "stats": stats,
            "sharpe_interval": [low, high],
            "comparison": comparison,
            "gap": gap_split(runs["rules"].decisions, cfg),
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
                    "held": round(r.held, 4),
                    "target": round(r.target, 4),
                    "size_cap": round(r.size_cap, 4),
                    "contributions": {f: round(getattr(r, f), 4) for f in FACTORS},
                }
                for d, r in zip(log.index, log.itertuples(), strict=True)
            ],
            "trades": [asdict(t) for t in result.trades],
        }
    )
