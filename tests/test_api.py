"""The web API returns valid data and refuses bad settings."""

import pytest
from fastapi.testclient import TestClient

from fivefactor.api import app

client = TestClient(app)


def test_report_has_every_section():
    body = client.get("/api/report/dev").json()
    for key in (
        "stats",
        "comparison",
        "what_ifs",
        "monthly",
        "yearly",
        "curve",
        "decisions",
        "trades",
    ):
        assert body[key], key
    assert all(d["reason"] for d in body["decisions"])  # every decision is explained
    assert all(t["entry_reason"] and t["exit_reason"] for t in body["trades"])


def test_unknown_period_is_404():
    assert client.get("/api/report/2030").status_code == 404


def test_simulate_runs_on_dev_only_and_validates():
    ok = client.post("/api/simulate", json={"overrides": {"w_pullback": 0}})
    assert ok.status_code == 200
    assert ok.json()["period"]["key"] == "dev"  # the holdout cannot be tuned against
    assert (
        client.post("/api/simulate", json={"overrides": {"risk_per_trade": 9}}).status_code == 422
    )
    assert client.post("/api/simulate", json={"overrides": {"hack": 1}}).status_code == 422
    for bad in (
        {"overrides": {"stop_atr": "3"}},
        {"overrides": {"stop_atr": True}},
        {"overides": {}},
    ):
        assert client.post("/api/simulate", json=bad).status_code == 422
    not_json = client.post(
        "/api/simulate", content='{"overrides": NaN}', headers={"content-type": "application/json"}
    )
    assert not_json.status_code == 422


def test_today_explains_itself():
    body = client.get("/api/today").json()
    assert body["action"] in {"BUY", "SELL", "HOLD", "STAY OUT"}
    assert body["reason"] and len(body["scores"]) == 5


def test_ai_review_is_typed_and_fails_closed(monkeypatch):
    from fivefactor import analyst, api

    good = {
        "stance": "agree",
        "confidence": 4,
        "factors_in_conflict": ["calm"],
        "biggest_risk": "trend reversal",
        "own_exposure_pct": 100,
        "own_reason": "All factors positive.",
        "briefing": "Fine.",
    }
    monkeypatch.setattr(analyst, "transport", lambda: "cli")
    monkeypatch.setattr(analyst, "_ask_cli", lambda prompt: good)
    assert analyst.review({"score": 0.3})["stance"] == "agree"

    # Claude's own size is held to the risk cap, and code turns it into the order.
    cfg = api.Config()
    assert analyst.decide(100, held=0.5, size_cap=0.8, cfg=cfg) == {
        "action": "BUY",
        "target": 0.8,
        "capped": True,
    }
    assert analyst.decide(0, held=0.5, size_cap=0.8, cfg=cfg)["action"] == "SELL"
    assert analyst.decide(50, held=0.5, size_cap=0.8, cfg=cfg)["action"] == "HOLD"

    # An answer outside the declared types is rejected, not passed on.
    monkeypatch.setattr(analyst, "_ask_cli", lambda prompt: {**good, "stance": "buy more!"})
    with pytest.raises(analyst.AnalystUnavailable):
        analyst.review({"score": 0.3})

    # No route to Claude: the endpoint says so instead of crashing the app.
    api._review.cache_clear()
    monkeypatch.setattr(analyst, "transport", lambda: None)
    assert client.get("/api/analyst").status_code == 503
    api._review.cache_clear()
