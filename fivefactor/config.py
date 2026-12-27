"""Every tunable number in the system lives here, with the reason it has that value."""

from dataclasses import dataclass, fields, replace

FACTORS = ("trend", "pullback", "calm", "macro", "attention")

# Data periods.
# DEV: every rule and setting was designed here, and all of it has been looked at.
# HOLDOUT: older data, downloaded only after the rules were frozen and run once.
WARMUP_START = "2015-07-01"  # indicators need ~1 year of history before the first trade
DEV_START = "2016-07-01"
DEV_END = "2026-12-24"
HOLDOUT_START = "2009-04-01"  # India VIX history starts March 2008, plus one year of warm-up
HOLDOUT_END = "2015-06-30"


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
    # The score is smoothed over about two weeks before it is used: acting on every
    # daily wobble was the main source of losing round trips in versions 1 and 2.
    smooth_days: int = 10
    # Position size is graded, not all-or-nothing. At or below `out_score` the system
    # holds nothing; at or above `full_score` it holds as much as the risk rule allows;
    # in between, pro rata. The index drifts up over time, so the scale is centred
    # below zero: being out is the position that needs evidence.
    full_score: float = 0.10
    out_score: float = -0.30
    # Only trade when the wanted position differs from the held one by more than this
    # share of equity. Stops small score moves turning into costs.
    rebalance_band: float = 0.20

    # --- strategy / sizing ---
    # Planned loss if the stop is hit with a full position, as a share of equity. With a
    # 3 ATR stop this caps the position near 90% of equity in calm markets and
    # shrinks it when the market gets rough.
    risk_per_trade: float = 0.03
    atr_days: int = 14
    # The stop sits this many ATRs under the first buy price and does not move. A stop
    # that trailed the price up was tried and dropped: it sold into dips that recovered.
    stop_atr: float = 3.0
    reentry_wait_days: int = 5  # trading days to sit out after a stop-out
    # True: the stop fires only if the CLOSE is under it, and sells at the next open.
    # False (the rule up to version 3): it fires the moment the day's low touches it.
    # Changed in version 4, after the final test: on 5 Oct 2012 a mistaken order crashed
    # the NIFTY 16% for a few minutes and an intraday stop sold at the bottom of it. On
    # design data the close-only stop did no worse. The price: a real fall runs until
    # the close, so a stop-out can cost more than `risk_per_trade`.
    stop_on_close: bool = True
    max_exposure: float = 1.0  # never borrow

    # --- targets and limits ---
    monthly_target: float = 0.01  # +1% of month-start equity: the yardstick for a month
    # Version 1 stopped trading for the rest of a month once the target was reached.
    # On dev data that cost about 2% a year (it sat out the best months), so it is off.
    # Set True to get the old rule back: no buying for the rest of that month.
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
    "smooth_days": (1, 60),
    "full_score": (-1.0, 1.0),
    "out_score": (-1.0, 1.0),
    "rebalance_band": (0.0, 1.0),
    "risk_per_trade": (0.001, 0.05),
    "atr_days": (2, 100),
    "stop_atr": (0.5, 10.0),
    "reentry_wait_days": (0, 60),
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
    if cfg.out_score >= cfg.full_score:
        raise ValueError("out_score must be below full_score")
    if sum(cfg.weights().values()) <= 0:
        raise ValueError("at least one factor weight must be positive")
    return cfg
