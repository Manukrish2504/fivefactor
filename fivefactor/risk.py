"""Risk rules: how much to buy, where the stop sits, and when trading is switched off.

These are pure functions of the account state so each rule can be tested on its own.
The backtest (and any future live loop) calls them; it never re-implements them.
"""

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
    cooloff_left: int = 0  # trading days still to sit out after a stop-out or breaker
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


def exposure_cap(price: float, atr: float, cfg: Config) -> float:
    """Largest share of equity to hold so that a stop-out loses about `risk_per_trade`.

    The stop sits `stop_atr` ATRs away, so a position worth X of equity loses
    X * stop_atr * atr / price if it is hit. Never above `max_exposure` (no borrowing).
    """
    stop_distance = cfg.stop_atr * atr
    if not (stop_distance > 0 and price > 0):  # also catches a not-yet-available (NaN) ATR
        return 0.0
    return min(cfg.max_exposure, cfg.risk_per_trade * price / stop_distance)


def update_month_locks(acct: Account, cfg: Config) -> None:
    """Latch the monthly loss limit (and the target, if `lock_after_target` is on).
    Once tripped they hold until next month, even if equity later drifts back."""
    if cfg.lock_after_target and acct.month_return >= cfg.monthly_target:
        acct.target_locked = True
    if acct.month_return <= -cfg.monthly_loss_limit:
        acct.loss_locked = True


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
        return (
            f"Cooling off after a stop-out or the drawdown breaker ({acct.cooloff_left} days left)"
        )
    if acct.loss_locked:
        return "Monthly loss limit reached: no new trades this month"
    if acct.target_locked:
        return f"Monthly target of {cfg.monthly_target:.0%} reached: no new trades this month"
    return None
