"""Claude as the trader: it reads the rulebook and the day's factor scores, and picks the position.

Every day Claude is asked one question, "what share of the account should we hold?",
and must answer from a fixed menu (0, 25, 50, 75 or 100 percent) with a short reason.
Code then does everything that involves money: it caps the size with the volatility
rule, places the stop-loss, applies the rebalance band and the loss limits. Claude
cannot override any of that.

Why this can be backtested: Claude is shown each day BLIND. It gets factor scores
only, never the date, the price or the ticker, so it cannot recognise the day and
remember what the market did next. Each day is asked on its own, with no memory of
other days.

Claude's answers are saved in data/agent/, one row per day. The backtest replays
that file, so it runs without Claude access and gives the same result every time.

Two ways to reach Claude, tried in this order:
  1. the Anthropic API, if ANTHROPIC_API_KEY or ANTHROPIC_AUTH_TOKEN is set;
  2. the `claude` command-line tool (Claude Code), which uses its own sign-in.
"""

import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

import anthropic
import pandas as pd
from pydantic import BaseModel, Field, ValidationError

from fivefactor.config import FACTORS, Config
from fivefactor.engine import composite

MODEL = "claude-opus-5-6"
CALLS_DIR = Path(__file__).resolve().parent.parent / "data" / "agent"
LOOK_BACK = {"now": 0, "week_ago": 5, "month_ago": 21}  # trading days


def rulebook(cfg: Config) -> str:
    """The system prompt: what the factors mean, the house formula, and what code enforces."""
    return f"""You are the trader for a paper-money account that holds one stock-index fund \
or cash. Long or flat only. Each day you get five factor scores and choose what share of the \
account to hold: 0, 25, 50, 75 or 100 percent.

The factors, each from -1 (avoid) to +1 (own), smoothed over about two weeks:
- trend: price against its 200-day average.
- pullback: positive after a sharp two-day dip, negative after a sharp run-up.
- calm: positive when expected volatility is low for the past year, negative when it is high.
- macro: positive when the currency and crude oil are easing, negative when they are rising.
- attention: positive when few people are reading about market crashes, negative when many are.
A factor shown as null has no data: ignore it.

The house formula: average the factors into a composite. Hold nothing at {cfg.out_score:+.2f} \
or below, a full position at {cfg.full_score:+.2f} or above, and a proportional share in \
between. You are shown the composite. Start from the formula and depart from it only when the \
state gives you a reason, such as factors that contradict each other or scores moving fast.

Code acts after you answer, and you cannot override it. It caps your size by volatility so \
that one stopped-out trade loses about {cfg.risk_per_trade:.0%} of the account. It places a \
stop-loss. It trades only when your size differs from the held size by more than \
{cfg.rebalance_band:.0%} of the account. Each buy or sell costs {cfg.cost_per_side:.3%}, so \
changing your mind often is expensive. It stops trading after a {cfg.monthly_loss_limit:.0%} \
loss in a month or a {cfg.drawdown_breaker:.0%} fall from the peak.

You are not told the date, the price or the position held. Decide from the state alone."""


class Call(BaseModel):
    """Claude's answer for one day. Field descriptions are the questions it is asked."""

    exposure_pct: Literal[0, 25, 50, 75, 100] = Field(
        description="The share of the account to hold, in percent."
    )
    conviction: Literal[1, 2, 3, 4, 5] = Field(
        description="How clear-cut is the state? 1 = factors conflict badly, 5 = they all agree."
    )
    main_risk: Literal[
        "trend reversal", "volatility spike", "macro shock", "crowd panic", "none stands out"
    ] = Field(description="Which risk does the state point to most?")
    reason: str = Field(
        description="Under 30 words, plain language: why this size, naming the scores relied on."
    )


class AgentUnavailable(RuntimeError):
    """No way to reach Claude on this machine, or the call did not return a usable answer."""


def blind_state(scores: pd.DataFrame, day: pd.Timestamp, cfg: Config) -> dict:
    """What Claude sees for `day`: smoothed scores now, a week ago and a month ago. No date."""
    i = scores.index.get_loc(day)
    weights = cfg.weights()
    rows = {label: scores.iloc[max(i - back, 0)] for label, back in LOOK_BACK.items()}
    return {
        "factors": {
            name: {label: round(float(row[name]), 2) for label, row in rows.items()}
            if weights[name] > 0
            else None  # factor not in use (no data for it in this period)
            for name in FACTORS
        },
        "composite": {
            label: round(composite(row.to_dict(), cfg)[0], 2) for label, row in rows.items()
        },
    }


def _schema() -> dict:
    """Call as a JSON schema with enums inlined, the form structured output accepts."""
    schema = Call.model_json_schema()
    for prop in schema["properties"].values():
        prop.pop("title", None)
    schema.pop("title", None)
    schema.pop("description", None)
    schema["additionalProperties"] = False
    return schema


def transport() -> str | None:
    """Which route to Claude is available: 'api', 'cli' or None."""
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return "api"
    return "cli" if shutil.which("claude") else None


def _ask_api(system: str, prompt: str, api_key: str | None = None) -> dict:
    # With no key given, the SDK finds the server's own (ANTHROPIC_API_KEY and friends).
    response = anthropic.Anthropic(api_key=api_key).messages.create(
        model=MODEL,
        max_tokens=8000,
        system=system,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": _schema()}},
        messages=[{"role": "user", "content": prompt}],
    )
    if response.stop_reason != "end_turn":  # refusal, max_tokens, schema_enforcement_failed
        raise AgentUnavailable(f"Claude returned no usable answer ({response.stop_reason})")
    return json.loads(next(b.text for b in reversed(response.content) if b.type == "text"))


def _ask_cli(system: str, prompt: str) -> dict:
    # No tools, no project settings, no MCP servers: one question in, one JSON answer out.
    command = [
        "claude", "-p", prompt, "--system-prompt", system, "--model", "opus", "--effort", "low",
        "--output-format", "json", "--json-schema", json.dumps(_schema()),
        "--tools", "", "--strict-mcp-config", "--setting-sources", "",
        "--no-session-persistence",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, timeout=180, check=False)
    try:
        answer = json.loads(done.stdout)["structured_output"]
    except (json.JSONDecodeError, KeyError, TypeError) as err:
        raise AgentUnavailable("The claude command did not return an answer") from err
    return answer


def ask(state: dict, cfg: Config, api_key: str | None = None) -> dict:
    """Ask Claude for today's position. Raises AgentUnavailable on any failure.

    `api_key` is a visitor's own Anthropic key: it is used for this one call, on their
    account, and is never stored or logged. Without it the server's own access is used.
    """
    route = "api" if api_key else transport()
    if route is None:
        raise AgentUnavailable(
            "No Claude access found. Set ANTHROPIC_API_KEY, or install and sign in to Claude Code."
        )
    prompt = json.dumps(state, indent=1)
    try:
        if route == "api":
            answer = _ask_api(rulebook(cfg), prompt, api_key)
        else:
            answer = _ask_cli(rulebook(cfg), prompt)
        # The answer came from a model: check it against the declared types before trusting it.
        return Call.model_validate(answer).model_dump()
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as err:
        raise AgentUnavailable("Anthropic did not accept that API key.") from err
    except (anthropic.APIError, subprocess.SubprocessError, OSError, ValidationError) as err:
        raise AgentUnavailable(f"No usable answer from Claude: {type(err).__name__}") from err


def load_calls(period: str) -> pd.DataFrame | None:
    """Claude's saved answers for a period, indexed by date, or None if it was never asked."""
    path = CALLS_DIR / f"{period}.csv"
    return pd.read_csv(path, index_col="date", parse_dates=True) if path.exists() else None


def fill_calls(period: str, scores: pd.DataFrame, days: pd.DatetimeIndex, cfg: Config) -> int:
    """Ask Claude about each day in `days` with no saved answer yet. Returns days still missing.

    Days are asked in parallel: each is independent, because Claude is never told the
    position held or what it answered on any other day. Safe to stop and run again.
    """
    saved = load_calls(period)
    todo = [day for day in days if saved is None or day not in saved.index]
    rows = [] if saved is None else [saved]

    def one(day: pd.Timestamp) -> dict | None:
        try:
            return {"date": day, **ask(blind_state(scores, day, cfg), cfg)}
        except AgentUnavailable:
            return None  # left missing; the backtest falls back to the formula on that day

    def save(answers: list[dict]) -> None:
        frames = [*rows, pd.DataFrame(answers).set_index("date")] if answers else rows
        if frames:
            CALLS_DIR.mkdir(exist_ok=True)
            pd.concat(frames).sort_index().to_csv(CALLS_DIR / f"{period}.csv")

    answers = []
    with ThreadPoolExecutor(max_workers=8) as pool:
        for n, answer in enumerate(pool.map(one, todo), 1):
            if answer:
                answers.append(answer)
            if n % 40 == 0:
                save(answers)
                print(f"  {period}: {n}/{len(todo)} asked, {n - len(answers)} failed", flush=True)
    save(answers)
    return len(todo) - len(answers)
