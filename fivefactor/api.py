"""Web API and static UI. Run: uv run uvicorn fivefactor.api:app

Read-only: nothing here places orders or touches real money. The only user input
is a settings dict for /api/simulate, which is validated in config.with_overrides.
"""

import contextlib
import hashlib
import json
import re
from dataclasses import asdict
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, StrictFloat, StrictInt

from fivefactor import agent
from fivefactor.config import Config, with_overrides
from fivefactor.engine import action_for, smoothed
from fivefactor.factors import FACTOR_INFO
from fivefactor.report import PERIODS, TRADERS, build_report, period_data, plain

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
CACHE_DIR = WEB_DIR.parent / "data" / "cache"
_KEY_SHAPE = re.compile(r"sk-ant-[A-Za-z0-9_-]{20,200}")
app = FastAPI(title="Five-Factor Trading Decision System", docs_url="/api/docs", redoc_url=None)


@lru_cache(maxsize=1)
def _fingerprint() -> str:
    """Changes whenever the code or the data does, so a saved report can never be out of date."""
    digest = hashlib.sha256()
    root = WEB_DIR.parent
    for path in sorted([*root.glob("fivefactor/*.py"), *root.glob("data/**/*.csv")]):
        digest.update(path.read_bytes())
    return digest.hexdigest()[:12]


@lru_cache(maxsize=4)
def _default_report(period: str, trader: str = "rules") -> dict:
    """The report with the frozen settings. It takes seconds to compute, so it is saved to
    disk and reused until the code or data changes. A hosted copy ships with the saved files:
    open the app once before deploying to make them."""
    saved = CACHE_DIR / f"{period}-{trader}-{_fingerprint()}.json"
    if saved.exists():
        return json.loads(saved.read_text())
    report = build_report(Config(), period, trader=trader)
    with contextlib.suppress(OSError):  # a hosted copy's disk is read-only: skip saving
        CACHE_DIR.mkdir(exist_ok=True)
        for stale in CACHE_DIR.glob(f"{period}-{trader}-*.json"):
            stale.unlink()
        saved.write_text(json.dumps(report))
    return report


def _report_or_404(period: str, trader: str) -> dict:
    if period not in PERIODS or trader not in TRADERS:
        raise HTTPException(
            404, f"period is one of {sorted(PERIODS)}, trader one of {sorted(TRADERS)}"
        )
    try:
        return _default_report(period, trader)
    except ValueError as err:  # Claude was never asked about this period
        raise HTTPException(404, str(err)) from err


class SimulateRequest(BaseModel):
    """Strict on purpose: no unknown keys, and no "3" or true quietly becoming a number."""

    model_config = ConfigDict(extra="forbid")
    overrides: dict[str, StrictFloat | StrictInt] = {}


@app.exception_handler(RequestValidationError)
async def bad_request(_request: Request, _err: RequestValidationError) -> JSONResponse:
    # Do not echo the rejected input back (it may not even be valid JSON, e.g. NaN).
    detail = 'Request must be JSON like {"overrides": {"setting": number}}'
    return JSONResponse({"detail": detail}, status_code=422)


@app.get("/api/meta")
def meta() -> dict:
    """Factor descriptions, default settings and the data periods."""
    return {
        "factors": FACTOR_INFO,
        "config": asdict(Config()),
        "periods": {
            k: {"start": s, "end": e, "label": label} for k, (s, e, label) in PERIODS.items()
        },
        "traders": {
            t: label
            for t, label in TRADERS.items()
            if t == "rules" or all(agent.load_calls(p) is not None for p in PERIODS)
        },
        "currency": "Indian rupees. Paper money only.",
        # False on a hosted copy: there, each visitor asks Claude with their own key.
        "claude_ready": agent.transport() is not None,
    }


@app.get("/api/report/{period}")
def report(period: str, trader: str = "rules") -> dict:
    """The full backtest report with the frozen default settings, for either trader."""
    return _report_or_404(period, trader)


@app.post("/api/simulate")
def simulate(req: SimulateRequest) -> dict:
    """Re-run the backtest with changed settings - on the DESIGN period only.

    The final test is deliberately not available here: once you tune settings against
    it, it stops being an honest test.
    """
    try:
        cfg = with_overrides(Config(), req.overrides)
    except ValueError as err:
        raise HTTPException(422, str(err)) from err
    return build_report(cfg, "dev", what_ifs=False)


@app.get("/api/today")
def today(trader: str = "rules") -> dict:
    """The trader's decision at the most recent close in the data, with its inputs."""
    market, factors = period_data("dev")
    last = _report_or_404("dev", trader)["decisions"][-1]
    row = market.iloc[-1]
    scores = smoothed(factors, Config())
    claude = {}
    if trader == "claude":  # what Claude was sent for this day, and what it answered
        answer = agent.load_calls("dev").iloc[-1]
        claude = {
            "sent": agent.blind_state(scores, scores.index[-1], Config()),
            "call": {"exposure_pct": answer["exposure_pct"], "conviction": answer["conviction"]},
        }
    return plain(
        {
            **last,
            **claude,
            "scores": scores.iloc[-1].to_dict(),
            "inputs": {
                "close": row["close"],
                "sma200": market["close"].rolling(200).mean().iloc[-1],
                "india_vix": row["vix"],
                "usdinr": row["usdinr"],
                "brent": row["brent"],
                "crash_reading_vs_normal": row["fear_views_7d"] / row["fear_views_90d"],
            },
        }
    )


def _live_call(api_key: str | None = None) -> dict:
    cfg = Config()
    _, factors = period_data("dev")
    scores = smoothed(factors, cfg)
    state = agent.blind_state(scores, scores.index[-1], cfg)
    call = agent.ask(state, cfg, api_key)
    saved = agent.load_calls("dev")
    day = today("claude" if saved is not None else "rules")
    target = min(call["exposure_pct"] / 100, day["size_cap"])
    return plain(
        {
            **call,
            "state": state,
            "target": target,
            "action": action_for(target, day["held"], cfg),
            "saved_exposure_pct": None
            if saved is None
            else saved["exposure_pct"].get(scores.index[-1]),
        }
    )


_own_live_call = lru_cache(maxsize=1)(_live_call)  # the server's own Claude: one call per start


@app.get("/api/agent/live")
def live_call(x_claude_key: str | None = Header(default=None)) -> dict:
    """Ask Claude now for its decision on the latest day, and show exactly what it was sent.

    The caller cannot change the prompt, so there is nothing for a visitor to inject.
    A visitor may send their own Anthropic key in the X-Claude-Key header; the call then
    runs on their account. The key is used once and is never stored, logged or echoed.
    Without a key the server's own Claude answers, at most once per server start.
    """
    if x_claude_key is not None and not _KEY_SHAPE.fullmatch(x_claude_key):
        raise HTTPException(400, "That does not look like an Anthropic API key (sk-ant-...).")
    try:
        return _live_call(x_claude_key) if x_claude_key else _own_live_call()
    except agent.AgentUnavailable as err:
        raise HTTPException(503, str(err)) from err


@app.get("/demo.mp4", include_in_schema=False)
def demo_video() -> FileResponse:
    """The narrated tour the app plays. A hosted copy serves `public/` itself, before this runs."""
    return FileResponse(WEB_DIR.parent / "public" / "demo.mp4")


app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
