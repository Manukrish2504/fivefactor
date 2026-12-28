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


def test_claude_today_shows_what_claude_was_sent():
    body = client.get("/api/today?trader=claude").json()
    assert body["call"]["exposure_pct"] in {0, 25, 50, 75, 100}
    assert set(body["sent"]) == {"factors", "composite"}  # scores only: no date, no price
    assert "sent" not in client.get("/api/today").json()


def test_claude_endpoints_fail_closed(monkeypatch):
    from fivefactor import agent, api

    assert client.get("/api/report/dev?trader=nobody").status_code == 404
    api._own_live_call.cache_clear()
    monkeypatch.setattr(agent, "transport", lambda: None)  # no route to Claude
    assert client.get("/api/agent/live").status_code == 503
    assert client.get("/api/meta").json()["claude_ready"] is False
    api._own_live_call.cache_clear()


def test_a_visitor_can_ask_claude_with_their_own_key(monkeypatch):
    from fivefactor import agent

    seen = []

    def fake_claude(_system, _prompt, api_key=None):
        seen.append(api_key)
        return {
            "exposure_pct": 50,
            "conviction": 3,
            "main_risk": "none stands out",
            "reason": "A made-up answer for the test.",
        }

    monkeypatch.setattr(agent, "transport", lambda: None)  # the server has no Claude of its own
    monkeypatch.setattr(agent, "_ask_api", fake_claude)
    key = "sk-ant-" + "x" * 40  # made up; never sent anywhere
    reply = client.get("/api/agent/live", headers={"X-Claude-Key": key})
    assert reply.status_code == 200 and reply.json()["exposure_pct"] == 50
    assert seen == [key]  # the visitor's key made the call
    assert key not in reply.text  # and it is not echoed back
    bad = client.get("/api/agent/live", headers={"X-Claude-Key": "password123"})
    assert bad.status_code == 400 and "password123" not in bad.text


def test_gap_to_the_index_adds_up():
    gap = client.get("/api/report/dev").json()["gap"]
    lost = sum(row["holding_less"] + row["timing"] for row in gap["rows"])
    assert gap["kept"] == pytest.approx(gap["index"] + lost, abs=1e-9)  # nothing unexplained
    assert all(0 <= row["kept_out"] <= 1 for row in gap["rows"])


def test_the_tour_video_is_served():
    reply = client.get("/demo.mp4", headers={"Range": "bytes=0-99"})
    assert reply.status_code in (200, 206) and reply.headers["content-type"] == "video/mp4"
