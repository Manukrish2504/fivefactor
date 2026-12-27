"""Decision engine: five factor scores in, one explained decision out."""

from dataclasses import dataclass

import pandas as pd

from fivefactor.config import FACTORS, Config

BUY, SELL, HOLD, STAY_OUT = "BUY", "SELL", "HOLD", "STAY OUT"

# Plain-language phrase for each factor when it pushes for / against owning the index.
_PHRASES = {
    "trend": ("price is above its 200-day average", "price is below its 200-day average"),
    "pullback": ("a sharp short-term dip", "a sharp short-term run-up"),
    "calm": ("India VIX is low for the year", "India VIX is high for the year"),
    "macro": ("rupee and crude are easing", "rupee and crude are rising"),
    "attention": ("crash-reading on Wikipedia is quiet", "crash-reading on Wikipedia is surging"),
}


@dataclass(frozen=True)
class Decision:
    action: str  # BUY, SELL, HOLD or STAY OUT
    target: float  # share of equity the system wants invested, 0 to 1
    score: float  # weighted composite in [-1, +1]
    contributions: dict[str, float]  # weight x score per factor; sums to `score`
    reason: str


def composite(scores: dict[str, float], cfg: Config) -> tuple[float, dict[str, float]]:
    """Weighted average of the factor scores, and each factor's share of it."""
    weights = cfg.weights()
    total = sum(weights.values())
    parts = {name: weights[name] / total * scores[name] for name in FACTORS}
    return sum(parts.values()), parts


def _explain(parts: dict[str, float]) -> str:
    """Name the factors that mattered, strongest first."""
    ranked = sorted(parts.items(), key=lambda kv: abs(kv[1]), reverse=True)
    bits = [
        f"{_PHRASES[name][0 if value > 0 else 1]} ({value:+.2f})"
        for name, value in ranked
        if abs(value) >= 0.02
    ]
    return "; ".join(bits) or "no factor has a view"


def smoothed(factors: pd.DataFrame, cfg: Config) -> pd.DataFrame:
    """Factor scores averaged over roughly `smooth_days`, using past days only."""
    return factors.ewm(span=cfg.smooth_days).mean()


def target_exposure(score: float, cfg: Config) -> float:
    """Share of equity to hold for a score: 0 at `out_score`, rising to full at `full_score`."""
    ramp = (score - cfg.out_score) / (cfg.full_score - cfg.out_score)
    return cfg.max_exposure * min(1.0, max(0.0, ramp))


def action_for(target: float, exposure: float, cfg: Config) -> str:
    """The order that moves a held position towards a wanted one, or leaves it alone.

    Nothing happens unless the two differ by more than `rebalance_band`, except that
    a wanted position of zero always sells everything.
    """
    if exposure > 0 and target == 0:
        return SELL
    if target - exposure > cfg.rebalance_band:
        return BUY
    if exposure - target > cfg.rebalance_band:
        return SELL
    return HOLD if exposure > 0 else STAY_OUT


def decide(
    scores: dict[str, float],
    cfg: Config,
    exposure: float,
    size_cap: float,
    call: tuple[float, str] | None = None,
) -> Decision:
    """Turn today's (smoothed) factor scores into BUY / SELL / HOLD / STAY OUT.

    `exposure` is the share of equity held now; `size_cap` is the most the risk rule
    allows (see risk.exposure_cap). The wanted position is the smaller of the cap and
    what the score asks for; `action_for` turns that into an order.

    `call` is Claude's answer for the day, (share to hold, reason), when Claude is the
    trader (see agent.py). It replaces the formula's size; the cap and the order logic
    are the same either way.
    """
    score, parts = composite(scores, cfg)
    if call:
        target = min(call[0], size_cap)
        why = call[1]
        wants = (
            f"Claude asks for {call[0]:.0%} invested, risk cap {size_cap:.0%}, now {exposure:.0%}"
        )
    else:
        target = min(target_exposure(score, cfg), size_cap)
        why = _explain(parts)
        wants = f"Score {score:+.2f} asks for {target:.0%} invested, now {exposure:.0%}"
    action = action_for(target, exposure, cfg)
    if action == HOLD:
        return Decision(HOLD, exposure, score, parts, f"{wants}: close enough, hold. {why}")
    if action == STAY_OUT:
        return Decision(STAY_OUT, 0.0, score, parts, f"{wants}: stay out. {why}")
    verb = "buy" if action == BUY else "sell everything" if target == 0 else "sell some"
    return Decision(action, target, score, parts, f"{wants}: {verb}. {why}")
