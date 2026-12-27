"""AI second opinion: Claude reads the day's state and answers a fixed set of typed questions.

The idea is borrowed from "system one" decision models such as Jev: structured state
goes in, and every answer is constrained to a declared type (a choice from a list, a
1-5 score) instead of free text. We do not use the open-source Jev reconstruction
itself: it ships untrained, and we have no data left to train or test a model on.

What this is NOT: part of the trading rules or the backtest. An LLM has read about
every market move in our data, so letting it decide on past dates would be look-ahead.
The rules decide; Claude reviews the decision the rules already made, for a human.

Two ways to reach Claude, tried in this order:
  1. the Anthropic API, if ANTHROPIC_API_KEY or ANTHROPIC_AUTH_TOKEN is set;
  2. the `claude` command-line tool (Claude Code), which uses its own sign-in.
"""

import json
import os
import shutil
import subprocess
from typing import Literal

import anthropic
from pydantic import BaseModel, Field, ValidationError

from fivefactor.config import FACTORS

MODEL = "claude-opus-5-6"

SYSTEM = """You review one decision made by a rule-based trading system for an Indian \
index ETF (NIFTYBEES, paper money only). The rules have already decided; you cannot \
change the decision. Your reader is a student who will act on the rules, not on you.

You get the day's state as JSON: five factor scores from -1 (avoid) to +1 (own), \
smoothed over about two weeks, the raw market readings behind them, the position the \
system wants, and its risk limits.

Judge only whether the decision follows sensibly from that state. Use nothing you may \
know about what markets did on or after the date given. Say plainly when the factors \
disagree with each other. Do not predict prices and do not give investment advice."""


class Review(BaseModel):
    """The typed answers. Field descriptions are the questions Claude is asked."""

    stance: Literal["agree", "agree with caution", "disagree"] = Field(
        description="Does the decision follow sensibly from the state?"
    )
    confidence: Literal[1, 2, 3, 4, 5] = Field(
        description="How clear-cut is the state? 1 = factors conflict badly, 5 = they all agree."
    )
    factors_in_conflict: list[Literal[*FACTORS]] = Field(
        description="Factors pointing the opposite way to the decision. Empty if none."
    )
    biggest_risk: Literal[
        "trend reversal", "volatility spike", "macro shock", "crowd panic", "none stands out"
    ] = Field(description="Which risk does the state itself point to most?")
    briefing: str = Field(
        description="Under 70 words, plain language, no jargon: what the state says and "
        "what would have to change for the system to act differently."
    )


class AnalystUnavailable(RuntimeError):
    """No way to reach Claude on this machine, or the call did not return a usable answer."""


def _schema() -> dict:
    """Review as a JSON schema with enums inlined, the form structured output accepts."""
    schema = Review.model_json_schema()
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


def _ask_api(prompt: str) -> dict:
    response = anthropic.Anthropic().messages.create(
        model=MODEL,
        max_tokens=8000,
        system=SYSTEM,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": _schema()}},
        messages=[{"role": "user", "content": prompt}],
    )
    if response.stop_reason != "end_turn":  # refusal, max_tokens, schema_enforcement_failed
        raise AnalystUnavailable(f"Claude returned no usable answer ({response.stop_reason})")
    return json.loads(next(b.text for b in reversed(response.content) if b.type == "text"))


def _ask_cli(prompt: str) -> dict:
    # No tools, no project settings, no MCP servers: one question in, one JSON answer out.
    command = [
        "claude", "-p", prompt, "--system-prompt", SYSTEM, "--model", "opus",
        "--output-format", "json", "--json-schema", json.dumps(_schema()),
        "--tools", "", "--strict-mcp-config", "--setting-sources", "",
        "--no-session-persistence",
    ]  # fmt: skip
    done = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)
    try:
        answer = json.loads(done.stdout)["structured_output"]
    except (json.JSONDecodeError, KeyError, TypeError) as err:
        raise AnalystUnavailable("The claude command did not return an answer") from err
    return answer


def review(state: dict) -> dict:
    """Ask Claude the typed questions about `state`. Raises AnalystUnavailable on any failure."""
    route = transport()
    if route is None:
        raise AnalystUnavailable(
            "No Claude access found. Set ANTHROPIC_API_KEY, or install and sign in to Claude Code."
        )
    prompt = "Review this decision.\n\n" + json.dumps(state, indent=1, sort_keys=True)
    try:
        answer = _ask_api(prompt) if route == "api" else _ask_cli(prompt)
    except (anthropic.APIError, subprocess.SubprocessError, OSError) as err:
        raise AnalystUnavailable(f"Could not reach Claude: {type(err).__name__}") from err
    # The answer came from a model: check it against the declared types before trusting it.
    try:
        checked = Review.model_validate(answer)
    except ValidationError as err:
        raise AnalystUnavailable("Claude's answer did not match the declared types") from err
    answered_by = MODEL if route == "api" else "Claude Opus through Claude Code"
    return {**checked.model_dump(), "via": route, "model": answered_by}
