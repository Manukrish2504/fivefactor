"""Risk rules: how much to buy, where the stop sits, and when trading is switched off.

These are pure functions of the account state so each rule can be tested on its own.
The backtest (and any future live loop) calls them; it never re-implements them.
"""

import math
from dataclasses import dataclass

from fivefactor.config import Config


@dataclass
class Account:
    """Running account state that the risk rules look at."""

    equity: float
    peak_equity: float  # highest equity since the last breaker reset
    month_start_equity: float
    target_locked: bool = False  # monthly target was reached; stays set until next month
    loss_locked: bool = False  # monthly loss limit was reached; stays set until next month
    cooloff_left: int = 0  # trading days still to sit out after a drawdown breaker
    switched_off: bool = False  # max total loss reached; needs a human to restart

    def start_month(self) -> None:
        """Call on the first trading day of a month: reset the monthly yardstick and locks."""
        self.month_start_equity = self.equity
        self.target_locked = self.loss_locked = False

    @property
    def month_return(self) -> float:
        return self.equity / self.month_start_equity - 1

    @property
    def drawdown(self) -> float:
        return 1 - self.equity / self.peak_equity


def position_size(equity: float, price: float, atr: float, cfg: Config) -> int:
    """Shares to buy so that hitting the initial stop loses `risk_per_trade` of equity.

    Capped so the position never costs more than `max_exposure` of equity (no borrowing).
    """
    stop_distance = cfg.stop_atr * atr
    if not (stop_distance > 0 and price > 0):  # also catches a not-yet-available (NaN) ATR
        return 0
    by_risk = cfg.risk_per_trade * equity / stop_distance
    by_cash = cfg.max_exposure * equity / (price * (1 + cfg.cost_per_side))
    return max(0, math.floor(min(by_risk, by_cash)))


def update_month_locks(acct: Account, cfg: Config) -> None:
    """Latch the monthly loss limit (and the target, if `lock_after_target` is on).
    Once tripped they hold until next month, even if equity later drifts back."""
    if cfg.lock_after_target and acct.month_return >= cfg.monthly_target:
        acct.target_locked = True
    if acct.month_return <= -cfg.monthly_loss_limit:
        acct.loss_locked = True


def trailing_stop(current_stop: float, close: float, atr: float, tight: bool, cfg: Config) -> float:
    """Ratchet the stop up behind the price; it never moves down.

    Once the monthly target is reached the stop trails closer, to protect the month.
    """
    distance = (cfg.tight_stop_atr if tight else cfg.stop_atr) * atr
    return max(current_stop, close - distance)


def forced_exit_reason(acct: Account, cfg: Config) -> str | None:
    """A limit that says 'get flat now', or None. Also updates the account's lockouts."""
    update_month_locks(acct, cfg)
    if acct.equity <= cfg.starting_coins * (1 - cfg.max_total_loss):
        acct.switched_off = True
        return f"Max total loss of {cfg.max_total_loss:.0%} reached: system switched off"
    if acct.drawdown >= cfg.drawdown_breaker:
        acct.cooloff_left = cfg.cooloff_days
        acct.peak_equity = acct.equity  # measure the next drawdown from here
        return (
            f"Drawdown breaker: {cfg.drawdown_breaker:.0%} below peak, "
            f"flat for {cfg.cooloff_days} days"
        )
    if acct.loss_locked:
        return f"Monthly loss limit of {cfg.monthly_loss_limit:.0%} reached: flat until next month"
    return None


def entry_block_reason(acct: Account, cfg: Config) -> str | None:
    """Why a new position may not be opened today, or None if it may."""
    if acct.switched_off:
        return "System is switched off after reaching the max total loss"
    if acct.cooloff_left > 0:
        return f"Cooling off after drawdown breaker ({acct.cooloff_left} days left)"
    if acct.loss_locked:
        return "Monthly loss limit reached: no new trades this month"
    if acct.target_locked:
        return f"Monthly target of {cfg.monthly_target:.0%} reached: no new trades this month"
    return None
