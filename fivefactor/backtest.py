"""Day-by-day simulation of the decision engine, strategy and risk rules.

Timing, the same every day, chosen so the system never acts on information it
could not have had:
  1. OPEN   - move the position to the size decided at yesterday's close, at today's open.
  2. DAY    - if the low touches the stop, sell everything at the stop price, or at the
              open if the market gapped below it (a stop is a trigger, not a guaranteed price).
  3. CLOSE  - mark the account, apply risk limits, compute today's decision.
              That decision is filled at tomorrow's open.
Costs are charged on every fill by worsening the fill price by `cost_per_side`.
A "trade" runs from the first buy to the sale of the last share; buys and part-sales in
between change its size, and its entry price is the average paid.
"""

from dataclasses import asdict, dataclass

import pandas as pd

from fivefactor import risk
from fivefactor.config import Config
from fivefactor.engine import BUY, HOLD, SELL, STAY_OUT, decide, smoothed
from fivefactor.factors import atr as compute_atr


@dataclass
class Trade:
    entry_date: str
    entry_price: float  # average price paid, costs included
    shares: int  # the most shares held at any time during the trade
    entry_reason: str
    initial_stop: float
    exit_date: str = ""
    exit_price: float = 0.0
    exit_reason: str = ""
    pnl: float = 0.0  # rupees, after costs
    pnl_pct_equity: float = 0.0  # pnl as a share of equity when the trade was opened
    costs: float = 0.0
    days_held: int = 0


@dataclass
class BacktestResult:
    equity: pd.Series  # account value at each close
    exposure: pd.Series  # share of equity invested at each close
    decisions: pd.DataFrame  # one row per day: action, score, reason, factor contributions
    trades: list[Trade]

    def trades_frame(self) -> pd.DataFrame:
        return pd.DataFrame([asdict(t) for t in self.trades])


def run_backtest(
    market: pd.DataFrame,
    factors: pd.DataFrame,
    cfg: Config,
    start: str,
    end: str,
    calls: pd.DataFrame | None = None,
) -> BacktestResult:
    """Simulate trading from `start` to `end` (inclusive) starting with all cash.

    With `calls` (Claude's saved answer per day, see agent.py) Claude picks the size
    instead of the formula. A day with no saved answer falls back to the formula.
    """
    asked = {} if calls is None else dict(zip(calls.index, calls.itertuples(), strict=True))
    atr = compute_atr(market, cfg.atr_days)
    scores = smoothed(factors, cfg)
    days = market.loc[start:end].index
    cash, shares, stop = cfg.starting_cash, 0, 0.0
    acct = risk.Account(cfg.starting_cash, cfg.starting_cash, cfg.starting_cash)
    trade: Trade | None = None
    entry_equity = entry_index = 0
    pending: tuple[float, str] | None = None  # (wanted exposure, reason) for the next open
    trades: list[Trade] = []
    rows = []

    def buy(i: int, qty: int, raw_price: float, reason: str) -> None:
        nonlocal cash, shares, trade, stop, entry_equity, entry_index
        price = raw_price * (1 + cfg.cost_per_side)
        if trade is None:
            stop = raw_price - cfg.stop_atr * atr.loc[days[i - 1]]  # ATR known at the decision
            entry_equity, entry_index = acct.equity, i
            trade = Trade(str(days[i].date()), price, 0, reason, stop)
        trade.entry_price = (shares * trade.entry_price + qty * price) / (shares + qty)
        trade.costs += qty * raw_price * cfg.cost_per_side
        shares, cash = shares + qty, cash - qty * price
        trade.shares = max(trade.shares, shares)

    def sell(i: int, qty: int, raw_price: float, reason: str) -> None:
        nonlocal cash, shares, trade
        price = raw_price * (1 - cfg.cost_per_side)
        shares, cash = shares - qty, cash + qty * price
        trade.costs += qty * raw_price * cfg.cost_per_side
        trade.pnl += qty * (price - trade.entry_price)
        if shares == 0:
            trade.exit_date, trade.exit_price, trade.exit_reason = (
                str(days[i].date()),
                price,
                reason,
            )
            trade.pnl_pct_equity = trade.pnl / entry_equity
            trade.days_held = i - entry_index
            trades.append(trade)
            trade = None

    for i, day in enumerate(days):
        bar = market.loc[day]
        if i > 0 and day.month != days[i - 1].month:
            acct.start_month()
        acct.cooloff_left = max(0, acct.cooloff_left - 1)

        # 1. OPEN: move to the position size decided yesterday.
        if pending:
            wanted_exposure, reason = pending
            equity_at_open = cash + shares * bar["open"]
            wanted = int(wanted_exposure * equity_at_open / (bar["open"] * (1 + cfg.cost_per_side)))
            if wanted > shares:
                buy(i, wanted - shares, bar["open"], reason)
            elif wanted < shares:
                sell(i, shares - wanted, bar["open"], reason)
        pending = None

        # 2. DAY: stop-loss on the whole position.
        if shares > 0 and not cfg.stop_on_close and bar["low"] <= stop:
            gapped = bar["open"] < stop
            sell(
                i,
                shares,
                min(bar["open"], stop),
                "Stop-loss hit" + (" (gapped below stop)" if gapped else ""),
            )
            acct.cooloff_left = max(acct.cooloff_left, cfg.reentry_wait_days)

        # 3. CLOSE: mark, apply limits, decide.
        acct.equity = cash + shares * bar["close"]
        acct.peak_equity = max(acct.peak_equity, acct.equity)
        exposure = shares * bar["close"] / acct.equity
        cap = risk.exposure_cap(bar["close"], atr.loc[day], cfg)
        call = (asked[day].exposure_pct / 100, asked[day].reason) if day in asked else None
        decision = decide(scores.loc[day].to_dict(), cfg, exposure, cap, call)
        action, target, reason = decision.action, decision.target, decision.reason

        forced = risk.forced_exit_reason(acct, cfg)
        if shares > 0 and cfg.stop_on_close and bar["close"] <= stop:
            forced = forced or "Stop-loss hit at the close"
            acct.cooloff_left = max(acct.cooloff_left, cfg.reentry_wait_days)
        if shares > 0 and forced:
            action, target, reason = SELL, 0.0, forced
        if action == BUY:
            blocked = risk.entry_block_reason(acct, cfg)
            if blocked:
                action, reason = (HOLD if shares > 0 else STAY_OUT), blocked
        if action in (BUY, SELL):
            pending = (target, reason)

        rows.append(
            {
                "date": day,
                "action": action,
                "score": decision.score,
                "reason": reason,
                "equity": acct.equity,
                "exposure": exposure,
                "held": exposure,  # position at the moment of the decision
                "target": target,  # position the system wants after it
                "size_cap": cap,
                # True while a loss limit, the breaker or a stop-out wait forbids buying.
                "locked": risk.entry_block_reason(acct, cfg) is not None,
                "close": bar["close"],
                "stop": stop if shares > 0 else None,
                **decision.contributions,
            }
        )

    if shares > 0:  # close the books so open profit is counted after costs
        sell(len(days) - 1, shares, market.loc[days[-1], "close"], "End of test period")
        rows[-1]["equity"] = cash
        rows[-1]["exposure"] = 0.0

    log = pd.DataFrame(rows).set_index("date")
    return BacktestResult(log["equity"], log["exposure"], log, trades)
