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
    final = cfg["starting_cash"] * (1 + s["total_return"])
    rows = [
        ["Start to end", f"₹{cfg['starting_cash']:,.0f} to ₹{final:,.0f}"],
        ["Total return", _pct(s["total_return"])],
        ["Return per year (CAGR)", _pct(s["cagr"], 2)],
        ["Largest drawdown", _pct(-s["max_drawdown"], 2)],
        ["Sharpe ratio (90% interval)", f"{s['sharpe']:.2f} ({low:.2f} to {high:.2f})"],
        ["Trades (first buy to last sale)", s["trades"]],
        ["Orders (every buy and sell, part-sales included)", s["orders"]],
        ["Win rate", f"{s['win_rate']:.0%}"],
        ["Profit factor (gross wins / gross losses)", f"{s['profit_factor']:.2f}"],
        [
            "Average win / average loss (of equity)",
            f"{_pct(s['avg_win_pct'], 2)} / {_pct(s['avg_loss_pct'], 2)}",
        ],
        [f"Worst trade (plan: {_pct(-cfg['risk_per_trade'], 0)})", _pct(s["worst_trade_pct"], 2)],
        ["Average share of equity invested", f"{s['exposure']:.0%}"],
        ["Trading costs paid", f"₹{s['total_costs']:,.0f}"],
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
                    d["name"] + (f" ({h['note']})" if h["note"] else ""),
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
            "Design return/yr",
            "Design Sharpe change",
            "Design drawdown",
            "Final test return/yr",
            "Final test Sharpe change",
            "Final test drawdown",
        ],
        rows,
    )


def _exits(r: dict) -> str:
    kinds = {
        "Stop-loss": 0,
        "Stop-loss after a gap": 0,
        "Score fell to the out line": 0,
        "Risk limit": 0,
    }
    for t in r["trades"]:
        reason = t["exit_reason"]
        if "gapped" in reason:
            kinds["Stop-loss after a gap"] += 1
        elif reason.startswith("Stop-loss"):
            kinds["Stop-loss"] += 1
        elif reason.startswith("Score"):
            kinds["Score fell to the out line"] += 1
        elif not reason.startswith("End of test"):
            kinds["Risk limit"] += 1
    return _table(["How trades ended", "Count"], [[k, v] for k, v in kinds.items()])


def _grid(grid: pd.DataFrame) -> str:
    stretches = [c.removesuffix(" return") for c in grid.columns if c.endswith(" return")]
    rows = [
        [g["change"]] + [f"{_pct(g[f'{s} return'], 1)} / {g[f'{s} sharpe']:.2f}" for s in stretches]
        for _, g in grid.iterrows()
    ]
    return _table(
        ["One change from the default"] + [f"{s}: return/yr / Sharpe" for s in stretches], rows
    )


# History, typed in by hand: earlier runs cannot be regenerated from the current code.
TEST_RUNS = [
    ["1", "Version 1", "2023 to 2026", "+5.03%", "Inflated by two bugs a review found. Discarded."],
    ["2", "Version 1, bugs fixed", "2023 to 2026", "+0.38%", "In cash 61% of the time."],
    [
        "3",
        "Version 2: lower buy and sell lines, no target lock",
        "2023 to 2026",
        "+1.61%",
        "Still whipsawed by its trailing stop. After three looks, 2023 to 2026 was no longer "
        "a fair test, so it became design data.",
    ],
    [
        "4",
        "Version 3: smoothed score, graded size, fixed stop",
        "2009 to 2015",
        "+4.06%",
        "Older data, downloaded after version 3 was committed, run once. The only blind run "
        "on this data.",
    ],
    [
        "5",
        "Claude as the trader, same factors and risk rules",
        "2009 to 2015",
        "see Claude as the trader",
        "Prompt committed first (`7b5e80c`), then run once. Not tuned afterwards. Claude lost "
        "10.6% of the account on 5 Oct 2012, when a mistaken order crashed the index for minutes "
        "and its intraday stop sold at the bottom.",
    ],
    [
        "6",
        "Version 4 (this report): the stop fires on a close under it, not an intraday touch",
        "2009 to 2015, second look",
        "see Summary",
        "Not a blind test: the change was prompted by run 5. It was checked on design data and "
        "committed (`60343e3`) before this rerun. Runs 4 and 5 gave +4.06% for the formula and "
        "+0.42% for Claude.",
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


def _claude(claude: dict[str, dict] | None) -> str:
    """The section comparing Claude as the trader with the fixed formula, period by period."""
    if not claude:
        return "Claude has not been asked yet. Run `uv run python -m fivefactor ask`.\n"
    rows = []
    for key, label in (("holdout", "Final test"), ("dev", "Design period")):
        r = claude[key]
        asked = f"{r['days_claude_answered']} of {len(r['decisions'])}"
        for c in (r["comparison"][0], r["comparison"][3], r["comparison"][1]):
            is_claude = c["name"].startswith("Claude")
            rows.append(
                [
                    label,
                    c["name"],
                    _pct(c["cagr"], 2),
                    _pct(-c["max_drawdown"], 2),
                    f"{c['sharpe']:.2f}",
                    f"{c['exposure']:.0%}",
                    str(c["trades"]),
                    asked if is_claude else "",
                ]
            )
    header = ["Period", "Trader", "Return per year", "Largest drawdown", "Sharpe"]
    return _table([*header, "Money at work", "Trades", "Days Claude answered"], rows)


def _luck(luck: dict[tuple[str, str], dict]) -> str:
    rows = [
        [
            {"holdout": "Final test", "dev": "Design period"}[period],
            {"rules": "Fixed formula", "claude": "Claude"}[trader],
            _pct(t["real"], 2),
            f"{t['beaten']} of {t['runs']}",
            _pct(t["median"], 2),
            f"{_pct(t['low'], 2)} to {_pct(t['high'], 2)}",
        ]
        for (period, trader), t in luck.items()
    ]
    header = ["Period", "Trader", "Real return per year", "Shuffled runs it beat"]
    return _table([*header, "Median shuffled run", "Range of shuffled runs"], rows)


def _gap(dev: dict, holdout: dict) -> str:
    def points(x: float) -> str:
        return f"{x * 100:+.1f}"

    rows = []
    for label, r in (("Design period", dev), ("Final test", holdout)):
        g = r["gap"]
        for row in g["rows"]:
            rows.append(
                [
                    label,
                    row["cause"],
                    _pct(row["kept_out"], 0).lstrip("+"),
                    points(row["holding_less"]),
                    points(row["timing"]),
                ]
            )
        less = sum(row["holding_less"] for row in g["rows"])
        timing = sum(row["timing"] for row in g["rows"])
        total = f"**Total: index {points(g['index'])}, system kept {points(g['kept'])}**"
        rows.append([label, total, "", f"**{points(less)}**", f"**{points(timing)}**"])
    header = ["Period", "Why money was out of the market", "Share kept out"]
    return _table([*header, "Cost of holding less", "Cost or gain from timing"], rows)


def _starts(starts: list[dict]) -> str:
    rows = [
        [
            s["start"],
            _pct(s["system"]["cagr"]),
            _pct(-s["system"]["max_drawdown"]),
            _pct(s["system"]["exposure"], 0).lstrip("+"),
            _pct(s["same_exposure"]["cagr"]),
            _pct(s["index"]["cagr"]),
        ]
        for s in starts
    ]
    header = ["Test starts", "System return/yr", "System worst fall", "Money at work"]
    return _table([*header, "Same exposure, no timing", "Buy and hold"], rows)


def render_report(
    dev: dict,
    holdout: dict,
    grid: pd.DataFrame,
    claude: dict[str, dict] | None = None,
    luck: dict[tuple[str, str], dict] | None = None,
    starts: list[dict] | None = None,
) -> str:
    h, d = holdout["stats"], dev["stats"]
    bh, matched = holdout["comparison"][1], holdout["comparison"][2]
    if h["cagr"] > matched["cagr"]:
        verdict = "The decisions added return over simply holding that exposure."
    else:
        verdict = "The decisions did not add return over simply holding that exposure."
    summary_rows = [
        [c["name"], _pct(c["cagr"], 2), _pct(-c["max_drawdown"], 2), f"{c['sharpe']:.2f}"]
        for c in holdout["comparison"]
    ]
    summary = _table(
        ["Final test, 2009 to 2015", "Return per year", "Largest drawdown", "Sharpe"], summary_rows
    )
    cfg = dev["config"]
    return f"""# Backtest report

Generated by `uv run python -m fivefactor report`. Do not edit by hand.

- Product: NIFTYBEES ETF (NIFTY 50), NSE cash segment, long or flat, daily bars.
- Money: ₹{cfg["starting_cash"]:,.0f} of paper money.
- Costs: {cfg["cost_per_side"] * 1e4:.1f} bps per side, charged on every fill.
- Timing: decide at the close, fill at the next open. The stop-loss and the limits are checked
  at the close too, so a fall within one day, or a gap, can overshoot them.
- Design period: {dev["period"]["start"]} to {dev["period"]["end"]}. Every rule and setting was
  chosen here, so its results flatter the system.
- Final test: {holdout["period"]["start"]} to {holdout["period"]["end"]}. This older data was
  downloaded only after the version 3 rules were committed. **The figures here are a second
  look**, made after one rule change (see "Every test run so far"); the blind run gave +4.06%.
  Two things differ from the design
  period and both are forced by the data: the NIFTY 50 index itself stands in for the ETF, and the
  Wikipedia factor is switched off because pageview data starts in July 2015. So the final test
  is a test of four factors, not five.

## Summary

{summary}

- **Return.** The system returned {_pct(h["cagr"], 2)} a year on the final test, against
  {_pct(bh["cagr"], 2)} for buy and hold and {_pct(matched["cagr"], 2)} for buy and hold at the
  same {h["exposure"]:.0%} exposure. {verdict}
- **Design period against final test.** The design period gave {_pct(d["cagr"], 2)} a year with a
  {_pct(-d["max_drawdown"], 2)} drawdown. The final test gave {_pct(h["cagr"], 2)} with
  {_pct(-h["max_drawdown"], 2)}.
- **Monthly target of {_pct(cfg["monthly_target"], 0)}.** Reached in {h["months_hit_target"]} of
  {h["months"]} final-test months. The average month was {_pct(h["avg_month"], 2)}.
- **Uncertainty.** The 90% interval for the final-test Sharpe ratio runs from
  {holdout["sharpe_interval"][0]:.2f} to {holdout["sharpe_interval"][1]:.2f}. Six years is too
  short to separate skill from luck.

{_period_section("Final test (older data, run once)", holdout)}
{_period_section("Design period (every rule was chosen here)", dev)}
## Claude as the trader

Here Claude, not the formula, picks the position size each day (0, 25, 50, 75 or 100 percent).
It is given the rulebook and the day's factor scores now, a week ago and a month ago. It is not
given the date, the price, the ticker or the position held, so it cannot recognise the day and
recall what the market did next. Each day is asked separately. Code applies the same risk cap,
stop-loss, rebalance band, loss limits and costs as for the formula. Claude's answers are saved in
`data/agent/` and the backtest replays them, so these figures do not change from run to run.
On a day with no saved answer the formula decides.

{_claude(claude)}
The prompt was piloted on one year of design data (July 2016 to June 2017), committed, and then
run once on the final test.

## Skill or luck?

Each trader's views are cut into blocks of about a month and the blocks are shuffled, so the
same views are held for the same number of days but at the wrong times. A trader with timing
skill should beat nearly all of its shuffled runs. Beating about half means the timing added
nothing.

{_luck(luck or {})}
## Where the gap to the index came from

The system made less than the index for two different reasons, and only one of them is a
failure. **Holding less** is the price of caution: money kept in cash earns nothing in a rising
market. **Timing** is what the decisions added or lost on top: a negative number means the
money was out on better-than-average days. Figures are points of index return per year, before
costs, for the fixed formula.

{_gap(dev, holdout)}

On the design years almost the whole gap is the cost of holding less. On the final test the
timing was also wrong, by about five points a year, and both the factors and the position-size
rule share the blame: each kept money out during the strongest stretches, above all the
rebound that began in April 2009, when daily swings were still large and the scores still low.

### Does the final test depend on its start date?

The same frozen rules, started later. The gap to "same exposure, no timing" is there from every
start, so it is not an accident of starting at the 2009 low. Started in January 2011 the system
lost 20% in a falling year, hit its total-loss limit and switched itself off, which is why its
money at work is so low on that row.

{_starts(starts or [])}

## Did each piece help?

The what-ifs below change the fixed formula's settings, so they describe the formula.

Each row re-runs the backtest with one thing changed. "Sharpe change" is the variant's Sharpe
minus the full system's. For "without X" rows, a negative number means the factor helped.
Rows marked "no Wikipedia data" could not be run on the final test and show zeros there.

### Leave one factor out

{_what_ifs(dev, holdout, "Leave one factor out")}

### One factor alone

{_what_ifs(dev, holdout, "One factor alone")}

### A sixth factor we tested and left out: insider buying

Built from NSE's public insider-trading register: of the companies whose promoters, directors
or key managers traded in the open market over the last 90 days, the share that were buying,
against its own one-year median. More buying than usual scores positive. Each row gives it one
factor's seat, with the same rules and weights. A negative Sharpe change means the swap made the
system worse. The register starts in late 2015 and stops in April 2026, so it cannot be run on
the final test and would have no opinion today.

{_what_ifs(dev, holdout, "Candidate factor: insider buying")}

### Decision engine

{_what_ifs(dev, holdout, "Decision engine")}

### Risk rules

{_what_ifs(dev, holdout, "Risk rules")}

### Trading costs

{_what_ifs(dev, holdout, "Trading costs")}

## Sensitivity (design period only)

The defaults were written down first. Each row changes one setting and re-runs three stretches
of the design period. No setting was changed because of this table; it is here to show that
the result does not depend on one exact value.

{_grid(grid)}

## Every test run so far

A test is only fair the first time. This is the full history.

{_table(["Run", "Rules", "Test data", "Return per year", "What happened next"], TEST_RUNS)}
"""
