"""Day-by-day simulation of the decision engine, strategy and risk rules.

Timing, the same every day, chosen so the system never acts on information it
could not have had:
  1. OPEN   - fill the order decided at yesterday's close, at today's open price.
  2. DAY    - if the low touches the stop, sell at the stop price, or at the open
              if the market gapped below it (a stop is a trigger, not a guaranteed price).
  3. CLOSE  - mark the account, apply risk limits, compute today's decision.
              That decision is filled at tomorrow's open.
Costs are charged on every fill by worsening the fill price by `cost_per_side`.
"""

from dataclasses import asdict, dataclass

import pandas as pd

from fivefactor import risk
from fivefactor.config import Config
from fivefactor.engine import BUY, SELL, STAY_OUT, decide
from fivefactor.factors import atr as compute_atr


@dataclass
class Trade:
    entry_date: str
    entry_price: float
    shares: int
    entry_reason: str
    initial_stop: float
    exit_date: str = ""
    exit_price: float = 0.0
    exit_reason: str = ""
    pnl: float = 0.0  # coins, after costs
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
    market: pd.DataFrame, factors: pd.DataFrame, cfg: Config, start: str, end: str
) -> BacktestResult:
    """Simulate trading from `start` to `end` (inclusive) starting with all cash."""
    atr = compute_atr(market, cfg.atr_days)
    days = market.loc[start:end].index
    cash, shares, stop = cfg.starting_coins, 0, 0.0
    acct = risk.Account(cfg.starting_coins, cfg.starting_coins, cfg.starting_coins)
    trade: Trade | None = None
    entry_equity = entry_index = 0
    pending: tuple[str, str] | None = None  # (BUY or SELL, reason) to fill at the next open
    trades: list[Trade] = []
    rows = []

    def sell(i: int, raw_price: float, reason: str) -> None:
        nonlocal cash, shares, trade
        price = raw_price * (1 - cfg.cost_per_side)
        cash += shares * price
        trade.costs += shares * raw_price * cfg.cost_per_side
        trade.exit_date, trade.exit_price, trade.exit_reason = str(days[i].date()), price, reason
        trade.pnl = shares * (price - trade.entry_price)
        trade.pnl_pct_equity = trade.pnl / entry_equity
        trade.days_held = i - entry_index
        trades.append(trade)
        shares, trade = 0, None

    for i, day in enumerate(days):
        bar = market.loc[day]
        if i > 0 and day.month != days[i - 1].month:
            acct.month_start_equity = acct.equity
        acct.cooloff_left = max(0, acct.cooloff_left - 1)

        # 1. OPEN: fill yesterday's decision.
        if pending and pending[0] == BUY and shares == 0:
            known_atr = atr.loc[days[i - 1]]  # sized with what was known at the decision
            qty = risk.position_size(acct.equity, bar["open"], known_atr, cfg)
            if qty > 0:
                price = bar["open"] * (1 + cfg.cost_per_side)
                shares, cash = qty, cash - qty * price
                stop = bar["open"] - cfg.stop_atr * known_atr
                entry_equity, entry_index = acct.equity, i
                trade = Trade(str(day.date()), price, qty, pending[1], stop)
                trade.costs = qty * bar["open"] * cfg.cost_per_side
        elif pending and pending[0] == SELL and shares > 0:
            sell(i, bar["open"], pending[1])
        pending = None

        # 2. DAY: stop-loss.
        if shares > 0 and bar["low"] <= stop:
            gapped = bar["open"] < stop
            sell(
                i,
                min(bar["open"], stop),
                "Stop-loss hit" + (" (gapped below stop)" if gapped else ""),
            )

        # 3. CLOSE: mark, apply limits, decide.
        acct.equity = cash + shares * bar["close"]
        acct.peak_equity = max(acct.peak_equity, acct.equity)
        decision = decide(factors.loc[day].to_dict(), cfg, in_position=shares > 0)
        action, reason = decision.action, decision.reason

        forced = risk.forced_exit_reason(acct, cfg)
        if shares > 0:
            if forced:
                action, reason = SELL, forced
            else:
                tight = risk.target_reached(acct, cfg)
                stop = risk.trailing_stop(stop, bar["close"], atr.loc[day], tight, cfg)
        elif action == BUY:
            blocked = risk.entry_block_reason(acct, cfg)
            if blocked:
                action, reason = STAY_OUT, blocked
        if action in (BUY, SELL):
            pending = (action, reason)

        rows.append(
            {
                "date": day,
                "action": action,
                "score": decision.score,
                "reason": reason,
                "equity": acct.equity,
                "exposure": shares * bar["close"] / acct.equity,
                "close": bar["close"],
                "stop": stop if shares > 0 else None,
                **decision.contributions,
            }
        )

    if shares > 0:  # close the books so open profit is counted after costs
        sell(len(days) - 1, market.loc[days[-1], "close"], "End of test period")
        rows[-1]["equity"] = cash
        rows[-1]["exposure"] = 0.0

    log = pd.DataFrame(rows).set_index("date")
    return BacktestResult(log["equity"], log["exposure"], log, trades)
