"""Web API and static UI. Run: uv run uvicorn fivefactor.api:app

Read-only: nothing here places orders or touches real money. The only user input
is a settings dict for /api/simulate, which is validated in config.with_overrides.
"""

from dataclasses import asdict
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, StrictFloat, StrictInt

from fivefactor import analyst
from fivefactor.config import Config, with_overrides
from fivefactor.engine import smoothed
from fivefactor.factors import FACTOR_INFO
from fivefactor.report import PERIODS, build_report, period_data, plain

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
app = FastAPI(title="Five-Factor Trading Decision System", docs_url="/api/docs", redoc_url=None)


@lru_cache(maxsize=2)
def _default_report(period: str) -> dict:
    return build_report(Config(), period)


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
        "currency": "Dumroo Coins (DC). Paper money only.",
    }


@app.get("/api/report/{period}")
def report(period: str) -> dict:
    """The full backtest report with the frozen default settings."""
    if period not in PERIODS:
        raise HTTPException(404, f"period must be one of {sorted(PERIODS)}")
    return _default_report(period)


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
def today() -> dict:
    """The system's decision at the most recent close in the data, with its inputs."""
    market, factors = period_data("dev")
    last = _default_report("dev")["decisions"][-1]
    row = market.iloc[-1]
    return plain(
        {
            **last,
            "scores": smoothed(factors, Config()).iloc[-1].to_dict(),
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


@lru_cache(maxsize=1)
def _review() -> dict:
    cfg = Config()
    rules = {
        k: getattr(cfg, k)
        for k in ("full_score", "out_score", "rebalance_band", "risk_per_trade", "stop_atr")
    }
    state = today()
    answer = analyst.review({**state, "rules": rules})
    own = analyst.decide(answer["own_exposure_pct"], state["held"], state["size_cap"], cfg)
    return {**answer, "own": own, "rules_decision": {k: state[k] for k in ("action", "target")}}


@app.get("/api/analyst")
def analyst_review() -> dict:
    """Claude's typed review of the latest decision, plus its own decision. Not backtested.

    Takes no input from the caller, so there is nothing for a visitor to inject into
    the prompt. The answer is cached: one call to Claude per server start.
    """
    try:
        return _review()
    except analyst.AnalystUnavailable as err:
        raise HTTPException(503, str(err)) from err


app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
