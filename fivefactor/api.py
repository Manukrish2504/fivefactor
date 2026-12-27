"""Web API and static UI. Run: uv run uvicorn fivefactor.api:app

Read-only: nothing here places orders or touches real money. The only user input
is a settings dict for /api/simulate, which is validated in config.with_overrides.
"""

from dataclasses import asdict
from functools import lru_cache
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, StrictFloat, StrictInt

from fivefactor.config import Config, with_overrides
from fivefactor.data import load_market
from fivefactor.factors import FACTOR_INFO, compute_factors
from fivefactor.report import PERIODS, build_report, plain

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
app = FastAPI(title="Five-Factor Trading Decision System", docs_url="/api/docs", redoc_url=None)


@lru_cache(maxsize=1)
def _data() -> tuple[pd.DataFrame, pd.DataFrame]:
    market = load_market()
    return market, compute_factors(market)


@lru_cache(maxsize=2)
def _default_report(period: str) -> dict:
    return build_report(*_data(), Config(), period)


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
    """Re-run the backtest with changed settings - on DEVELOPMENT data only.

    The holdout is deliberately not available here: once you tune settings against
    it, it stops being an honest test.
    """
    try:
        cfg = with_overrides(Config(), req.overrides)
    except ValueError as err:
        raise HTTPException(422, str(err)) from err
    return build_report(*_data(), cfg, "dev", what_ifs=False)


@app.get("/api/today")
def today() -> dict:
    """The system's decision at the most recent close in the data, with its inputs."""
    market, factors = _data()
    last = _default_report("holdout")["decisions"][-1]
    row = market.iloc[-1]
    return plain(
        {
            **last,
            "scores": factors.iloc[-1].to_dict(),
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


app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
