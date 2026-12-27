"""Render the backtest report as Markdown (docs/BACKTEST_REPORT.md)."""

import pandas as pd

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _pct(x: float | None, digits: int = 1) -> str:
    return "n/a" if x is None else f"{x * 100:+.{digits}f}%"


def _table(header: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def _headline(r: dict) -> str:
    s, cfg = r["stats"], r["config"]
    low, high = r["sharpe_interval"]
    final = cfg["starting_coins"] * (1 + s["total_return"])
    rows = [
        ["Start to end", f"{cfg['starting_coins']:,.0f} DC to {final:,.0f} DC"],
        ["Total return", _pct(s["total_return"])],
        ["Return per year (CAGR)", _pct(s["cagr"], 2)],
        ["Largest drawdown", _pct(-s["max_drawdown"], 2)],
        ["Sharpe ratio (90% interval)", f"{s['sharpe']:.2f} ({low:.2f} to {high:.2f})"],
        ["Trades", s["trades"]],
        ["Win rate", f"{s['win_rate']:.0%}"],
        ["Profit factor (gross wins / gross losses)", f"{s['profit_factor']:.2f}"],
        [
            "Average win / average loss (of equity)",
            f"{_pct(s['avg_win_pct'], 2)} / {_pct(s['avg_loss_pct'], 2)}",
        ],
        ["Worst trade (plan: -2.0%)", _pct(s["worst_trade_pct"], 2)],
        ["Average share of equity invested", f"{s['exposure']:.0%}"],
        ["Trading costs paid", f"{s['total_costs']:,.0f} DC"],
    ]
    return _table(["Measure", "Result"], rows)


def _targets(r: dict) -> str:
    s, cfg = r["stats"], r["config"]
    rows = [
        [
            "Monthly profit target",
            _pct(cfg["monthly_target"], 0),
            f"hit in {s['months_hit_target']} of {s['months']} months; "
            f"average month {_pct(s['avg_month'], 2)}",
        ],
        [
            "Max loss per trade (planned)",
            _pct(-cfg["risk_per_trade"], 0),
            f"worst trade {_pct(s['worst_trade_pct'], 2)} (gaps can jump the stop)",
        ],
        [
            "Monthly loss limit",
            _pct(-cfg["monthly_loss_limit"], 0),
            f"worst month {_pct(s['worst_month'], 2)}",
        ],
        [
            "Drawdown breaker",
            _pct(-cfg["drawdown_breaker"], 0),
            f"largest drawdown {_pct(-s['max_drawdown'], 2)}",
        ],
        ["Max total loss (kill switch)", _pct(-cfg["max_total_loss"], 0), "never reached"],
    ]
    return _table(["Target or limit", "Setting", "What happened"], rows)


def _comparison(r: dict) -> str:
    rows = [
        [
            c["name"],
            _pct(c["cagr"], 2),
            f"{c['sharpe']:.2f}",
            _pct(-c["max_drawdown"], 1),
            f"{c['exposure']:.0%}",
        ]
        for c in r["comparison"]
    ]
    return _table(
        ["", "Return per year", "Sharpe", "Largest drawdown", "Share of equity invested"], rows
    )


def _yearly(r: dict) -> str:
    rows = [[y["year"], _pct(y["ret"]), _pct(y["benchmark"])] for y in r["yearly"]]
    return _table(["Year", "5-factor system", "Buy and hold"], rows)


def _monthly(r: dict) -> str:
    """Year x month grid. Bold = month reached the target."""
    grid: dict[str, dict[int, str]] = {}
    for m in r["monthly"]:
        year, month = m["month"].split("-")
        cell = _pct(m["ret"])
        grid.setdefault(year, {})[int(month)] = f"**{cell}**" if m["hit_target"] else cell
    rows = [[year] + [cells.get(i, "") for i in range(1, 13)] for year, cells in grid.items()]
    return _table(["Year"] + MONTHS, rows)


def _what_ifs(dev: dict, holdout: dict, group: str) -> str:
    rows = []
    for d, h in zip(dev["what_ifs"], holdout["what_ifs"], strict=True):
        if d["group"] == group:
            rows.append(
                [
                    d["name"],
                    _pct(d["cagr"], 2),
                    f"{d['sharpe_change']:+.2f}",
                    _pct(-d["max_drawdown"], 1),
                    _pct(h["cagr"], 2),
                    f"{h['sharpe_change']:+.2f}",
                    _pct(-h["max_drawdown"], 1),
                ]
            )
    return _table(
        [
            "Variant",
            "Dev return/yr",
            "Dev Sharpe change",
            "Dev drawdown",
            "Holdout return/yr",
            "Holdout Sharpe change",
            "Holdout drawdown",
        ],
        rows,
    )


def _exits(r: dict) -> str:
    kinds = {
        "Stop-loss": 0,
        "Stop-loss after a gap": 0,
        "Score fell to the sell line": 0,
        "Risk limit": 0,
    }
    for t in r["trades"]:
        reason = t["exit_reason"]
        if "gapped" in reason:
            kinds["Stop-loss after a gap"] += 1
        elif reason.startswith("Stop-loss"):
            kinds["Stop-loss"] += 1
        elif reason.startswith("Score"):
            kinds["Score fell to the sell line"] += 1
        elif not reason.startswith("End of test"):
            kinds["Risk limit"] += 1
    return _table(["How trades ended", "Count"], [[k, v] for k, v in kinds.items()])


def _grid(grid: pd.DataFrame) -> str:
    rows = [
        [
            f"{g.buy_threshold:+.2f}",
            f"{g.sell_threshold:+.2f}",
            f"{g.risk_per_trade:.0%}",
            _pct(-g.monthly_loss_limit, 0),
            _pct(g.train_cagr, 2),
            f"{g.train_sharpe:.2f}",
            _pct(g.val_cagr, 2),
            f"{g.val_sharpe:.2f}",
        ]
        for g in grid.itertuples()
    ]
    return _table(
        [
            "Buy line",
            "Sell line",
            "Risk per trade",
            "Monthly loss limit",
            "Train return/yr",
            "Train Sharpe",
            "Validation return/yr",
            "Validation Sharpe",
        ],
        rows,
    )


# History, typed in by hand: earlier runs cannot be regenerated from the current code.
HOLDOUT_RUNS = [
    [
        "1",
        "Version 1 (commit e4c514b)",
        "+5.03%",
        "A review found a look-ahead in the opening price and a monthly lock that did not "
        "latch. Result discarded.",
    ],
    [
        "2",
        "Version 1, bugs fixed (c0766bc)",
        "+0.38%",
        "Honest result for version 1. It sat in cash 61% of the time while the index rose.",
    ],
    [
        "3",
        "Version 2 (this report)",
        "see Summary",
        "Redesigned on development data only: lower buy and sell lines, no target lock.",
    ],
]


def _period_section(title: str, r: dict) -> str:
    p = r["period"]
    return f"""## {title}: {p["start"]} to {p["end"]}

{_headline(r)}

### Against targets and limits

{_targets(r)}

### Against buy and hold

{_comparison(r)}

"Buy and hold at same exposure" holds the system's average share of equity in the ETF every day,
rebalanced daily at no cost. It has the same exposure but no timing, so it shows what the
decisions themselves add.

### Profit by year

{_yearly(r)}

### Profit by month (bold = reached the monthly target)

{_monthly(r)}

{_exits(r)}
"""


def render_report(dev: dict, holdout: dict, grid: pd.DataFrame) -> str:
    h, d = holdout["stats"], dev["stats"]
    bh, matched = holdout["comparison"][1], holdout["comparison"][2]
    if h["cagr"] > matched["cagr"]:
        verdict = "The decisions added return over simply holding that exposure."
    else:
        verdict = "The decisions did not add return over simply holding that exposure."
    summary_rows = [
        [c["name"], _pct(c["cagr"], 2), _pct(-c["max_drawdown"], 2)] for c in holdout["comparison"]
    ]
    summary = _table(["Holdout, 2023 to 2026", "Return per year", "Largest drawdown"], summary_rows)
    cfg = holdout["config"]
    return f"""# Backtest report

Generated by `uv run python -m fivefactor report`. Do not edit by hand.

- Product: NIFTYBEES ETF (NIFTY 50), NSE cash segment, long or flat, daily bars.
- Money: {cfg["starting_coins"]:,.0f} Dumroo Coins (DC) of paper money.
- Costs: {cfg["cost_per_side"] * 1e4:.1f} bps per side, charged on every fill.
- Timing: decide at the close, fill at the next open. A stop fills at the stop price, or at
  the open if the market gaps past it. Limits are checked at the close, so a gap can overshoot them.

## Summary

{summary}

- **Return.** The system returned {_pct(h["cagr"], 2)} a year on the holdout, against
  {_pct(bh["cagr"], 2)} for buy and hold and {_pct(matched["cagr"], 2)} for buy and hold at the
  same {h["exposure"]:.0%} exposure. {verdict}
- **Development against holdout.** Development gave {_pct(d["cagr"], 2)} a year with a
  {_pct(-d["max_drawdown"], 2)} drawdown. The holdout gave {_pct(h["cagr"], 2)} with
  {_pct(-h["max_drawdown"], 2)}.
- **Monthly target of {_pct(cfg["monthly_target"], 0)}.** Reached in {h["months_hit_target"]} of
  {h["months"]} holdout months. The average month was {_pct(h["avg_month"], 2)}.
- **Uncertainty.** The 90% interval for the holdout Sharpe ratio runs from
  {holdout["sharpe_interval"][0]:.2f} to {holdout["sharpe_interval"][1]:.2f}. Four years is too
  short to separate skill from luck.

{_period_section("Holdout (never used to choose a rule or a setting)", holdout)}
{_period_section("Development (rules were designed here)", dev)}
## Did each factor help?

Each row re-runs the backtest with one thing changed. "Sharpe change" is the variant's Sharpe
minus the full system's. For "without X" rows, a negative number means the factor helped.

### Leave one factor out

{_what_ifs(dev, holdout, "Leave one factor out")}

### One factor alone

{_what_ifs(dev, holdout, "One factor alone")}

### Risk rules

{_what_ifs(dev, holdout, "Risk rules")}

### Trading costs

{_what_ifs(dev, holdout, "Trading costs")}

## The parameter search (development data only)

Twelve settings were tried, on train (2016-07 to 2020-12) and validation (2021 to 2022). The
rule, the same one version 1 used, was to take the best train Sharpe. The holdout was not used.

{_grid(grid)}

## Every holdout run so far

The holdout is only a fair test the first time. It has been run three times, so read the
current figure with that in mind.

{_table(["Run", "Rules", "Holdout return per year", "What happened next"], HOLDOUT_RUNS)}
"""
