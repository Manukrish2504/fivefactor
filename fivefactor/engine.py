"""Decision engine: five factor scores in, one explained decision out."""

from dataclasses import dataclass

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


def decide(scores: dict[str, float], cfg: Config, in_position: bool) -> Decision:
    """Turn today's factor scores into BUY / SELL / HOLD / STAY OUT.

    Flat:  BUY when the score reaches `buy_threshold`, otherwise STAY OUT.
    Long:  SELL when the score falls to `sell_threshold`, otherwise HOLD.
    The gap between the two thresholds stops the system flip-flopping on small moves.
    """
    score, parts = composite(scores, cfg)
    why = _explain(parts)
    if in_position:
        if score <= cfg.sell_threshold:
            return Decision(SELL, score, parts, f"Score {score:+.2f} fell to the sell line: {why}")
        return Decision(HOLD, score, parts, f"Score {score:+.2f} is above the sell line: {why}")
    if score >= cfg.buy_threshold:
        return Decision(BUY, score, parts, f"Score {score:+.2f} reached the buy line: {why}")
    return Decision(STAY_OUT, score, parts, f"Score {score:+.2f} is below the buy line: {why}")
