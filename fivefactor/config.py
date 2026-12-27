"""Every tunable number in the system lives here, with the reason it has that value."""

from dataclasses import dataclass, fields, replace

FACTORS = ("trend", "pullback", "calm", "macro", "attention")

# Data periods. The holdout was not looked at while the rules below were chosen.
WARMUP_START = "2015-07-01"  # indicators need ~1 year of history before the first trade
DEV_START = "2016-07-01"
DEV_END = "2022-12-31"
HOLDOUT_START = "2023-01-01"
HOLDOUT_END = "2026-12-24"


@dataclass(frozen=True)
class Config:
    # --- money (paper only) ---
    starting_coins: float = 1_000_000.0  # Dumroo Coins; 1 DC behaves like 1 rupee

    # --- decision engine ---
    # Equal weights: with five factors and ~6 years of dev data, fitted weights would
    # mostly fit noise. Equal weighting is the zero-parameter choice.
    w_trend: float = 0.2
    w_pullback: float = 0.2
    w_calm: float = 0.2
    w_macro: float = 0.2
    w_attention: float = 0.2
    # Both lines sit below zero on purpose. The index drifts up over time, so being out
    # of it is the position that needs evidence: own it unless the factors are clearly
    # negative. (Version 1 asked for positive evidence to buy and sat in cash half the
    # time.) The exact values come from a 12-trial grid on dev data only (tune.py).
    # The gap between the two lines stops small wobbles causing churn.
    buy_threshold: float = -0.10  # composite score at or above this -> BUY
    sell_threshold: float = -0.30  # composite score at or below this -> SELL

    # --- strategy / sizing ---
    # Planned loss if the initial stop is hit, as a share of equity. 2% or 3% was part
    # of the grid; 2% had the better train Sharpe.
    risk_per_trade: float = 0.02
    atr_days: int = 14
    stop_atr: float = 3.0  # initial and trailing stop distance in ATRs
    tight_stop_atr: float = 1.5  # trailing distance after a target lock (see below)
    max_exposure: float = 1.0  # never borrow

    # --- targets and limits ---
    monthly_target: float = 0.01  # +1% of month-start equity: the yardstick for a month
    # Version 1 stopped trading for the rest of a month once the target was reached.
    # On dev data that cost about 2% a year (it sat out the best months), so it is off.
    # Set True to get the old rule back: no new trades that month and a tighter stop.
    lock_after_target: bool = False
    monthly_loss_limit: float = 0.04  # -4% in a month: go flat until the next month
    drawdown_breaker: float = 0.12  # -12% from peak equity: go flat and cool off
    cooloff_days: int = 20  # trading days to sit out after the breaker trips
    max_total_loss: float = 0.20  # -20% from starting coins: system switches itself off

    # --- costs (NSE cash-segment ETF delivery, Dec 2026 rates) ---
    # ~2 bps statutory charges + 5 bps slippage at the open, per side.
    cost_per_side: float = 0.00075

    def weights(self) -> dict[str, float]:
        return {name: getattr(self, f"w_{name}") for name in FACTORS}


# Allowed range for each field when a config arrives from the web UI.
_BOUNDS: dict[str, tuple[float, float]] = {
    "starting_coins": (1_000, 1e9),
    **{f"w_{name}": (0.0, 1.0) for name in FACTORS},
    "buy_threshold": (-1.0, 1.0),
    "sell_threshold": (-1.0, 1.0),
    "risk_per_trade": (0.001, 0.05),
    "atr_days": (2, 100),
    "stop_atr": (0.5, 10.0),
    "tight_stop_atr": (0.5, 10.0),
    "max_exposure": (0.0, 1.0),
    "monthly_target": (0.0, 1.0),
    "monthly_loss_limit": (0.001, 1.0),
    "drawdown_breaker": (0.001, 1.0),
    "cooloff_days": (0, 250),
    "max_total_loss": (0.001, 1.0),
    "cost_per_side": (0.0, 0.01),
}


def with_overrides(base: Config, overrides: dict) -> Config:
    """Return `base` with user-supplied overrides applied, rejecting anything out of range."""
    types = {f.name: f.type for f in fields(Config)}
    clean = {}
    for key, value in overrides.items():
        if key not in _BOUNDS:
            raise ValueError(f"unknown setting: {key}")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{key} must be a number")
        if types[key] in (int, "int") and value != int(value):
            raise ValueError(f"{key} must be a whole number")
        low, high = _BOUNDS[key]
        if not low <= value <= high:
            raise ValueError(f"{key} must be between {low} and {high}")
        clean[key] = int(value) if types[key] in (int, "int") else float(value)
    cfg = replace(base, **clean)
    if cfg.sell_threshold >= cfg.buy_threshold:
        raise ValueError("sell_threshold must be below buy_threshold")
    if sum(cfg.weights().values()) <= 0:
        raise ValueError("at least one factor weight must be positive")
    return cfg
