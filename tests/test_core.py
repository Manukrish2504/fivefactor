"""Checks for the rules that would cost money, or honesty, if they broke."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from fivefactor import agent, risk
from fivefactor.backtest import run_backtest
from fivefactor.config import FACTORS, Config, with_overrides
from fivefactor.data import load_market, repair_split_glitches
from fivefactor.engine import BUY, HOLD, SELL, STAY_OUT, decide, smoothed, target_exposure
from fivefactor.factors import compute_factors

CFG = Config()


def scores(value: float) -> dict[str, float]:
    return dict.fromkeys(FACTORS, value)


# ---------- data ----------


def test_split_glitch_is_repaired():
    px = pd.DataFrame(
        {
            c: [100.0, 101.0, 10.2, 10.3, 104.0]
            for c in ("open", "high", "low", "close", "adj_close")
        }
    )
    px["volume"] = 1000.0
    fixed = repair_split_glitches(px)
    assert fixed["close"].tolist() == [100.0, 101.0, 102.0, 103.0, 104.0]


def test_real_data_has_no_impossible_moves():
    market = load_market()
    assert market["close"].pct_change().abs().max() < 0.2  # NSE halts trading at 20%
    assert (market["low"] <= market[["open", "close"]].min(axis=1) + 1e-9).all()
    assert (market["high"] >= market[["open", "close"]].max(axis=1) - 1e-9).all()


def test_factors_do_not_look_ahead():
    """A factor's value on day D must not change when later days are deleted."""
    market = load_market()
    cut = market.index[1500]
    full = compute_factors(market).loc[cut]
    truncated = compute_factors(market.loc[:cut]).loc[cut]
    pd.testing.assert_series_equal(full, truncated)


def test_candidate_insider_factor_is_bounded_and_does_not_look_ahead():
    from fivefactor.factors import insider

    market = load_market()
    score = insider(market)
    assert (score.dropna().abs() <= 1).all()
    assert score.loc["2026-06-01":].isna().all()  # the register stops in April 2026
    cut = market.index[1500]
    assert insider(market.loc[:cut]).loc[cut] == score.loc[cut]
    assert load_market(early=True)["insider_buy_share"].isna().all()


def test_factor_scores_are_bounded():
    f = compute_factors(load_market())
    assert f.notna().all().all()
    assert (f.abs() <= 1).all().all()


# ---------- decision engine ----------


def test_position_size_is_graded_by_the_score():
    cfg = replace(CFG, full_score=0.2, out_score=-0.2, rebalance_band=0.1)
    assert target_exposure(0.5, cfg) == 1.0
    assert target_exposure(0.0, cfg) == pytest.approx(0.5)
    assert target_exposure(-0.5, cfg) == 0.0
    assert decide(scores(0.5), cfg, exposure=0.0, size_cap=1.0).action == BUY
    assert decide(scores(0.0), cfg, exposure=0.45, size_cap=1.0).action == HOLD  # inside the band
    assert decide(scores(0.0), cfg, exposure=0.9, size_cap=1.0).target == pytest.approx(0.5)
    assert decide(scores(0.0), cfg, exposure=0.9, size_cap=1.0).action == SELL  # sell some
    assert decide(scores(-0.5), cfg, exposure=0.05, size_cap=1.0).action == SELL  # always exits
    assert decide(scores(-0.5), cfg, exposure=0.0, size_cap=1.0).action == STAY_OUT  # never short
    assert decide(scores(0.5), cfg, exposure=0.0, size_cap=0.6).target == 0.6  # risk cap wins


def test_smoothing_uses_only_the_past():
    f = pd.DataFrame({"trend": [0.0, 0.0, 1.0, 1.0]})
    s = smoothed(f, replace(CFG, smooth_days=3))["trend"]
    assert s.iloc[1] == 0.0 and 0 < s.iloc[2] < s.iloc[3] < 1


def test_contributions_add_up_to_the_score_and_are_explained():
    s = {"trend": 1.0, "pullback": -0.5, "calm": 0.2, "macro": 0.0, "attention": -1.0}
    d = decide(s, CFG, exposure=0.0, size_cap=1.0)
    assert d.score == pytest.approx(sum(d.contributions.values()))
    assert d.score == pytest.approx(np.mean(list(s.values())))
    assert "200-day average" in d.reason and "Wikipedia" in d.reason


def test_zero_weight_removes_a_factor():
    cfg = replace(CFG, w_attention=0.0)
    s = {**scores(0.4), "attention": -1.0}
    assert decide(s, cfg, exposure=0.0, size_cap=1.0).score == pytest.approx(0.4)


# ---------- risk rules ----------


def test_position_size_risks_the_planned_amount():
    cap = risk.exposure_cap(price=100, atr=1.5, cfg=CFG)
    loss_if_stopped = cap * CFG.stop_atr * 1.5 / 100  # share of equity lost at the stop
    assert loss_if_stopped == pytest.approx(CFG.risk_per_trade)


def test_position_size_never_borrows():
    assert risk.exposure_cap(price=100, atr=0.01, cfg=CFG) == CFG.max_exposure  # tiny stop
    assert risk.exposure_cap(price=100, atr=float("nan"), cfg=CFG) == 0.0  # no ATR yet


LOCKING = replace(CFG, lock_after_target=True)  # the optional version 1 target rule


def test_limits_block_new_trades():
    acct = risk.Account(equity=1_012_000, peak_equity=1_012_000, month_start_equity=1_000_000)
    risk.update_month_locks(acct, CFG)
    assert risk.entry_block_reason(acct, CFG) is None  # the target is a yardstick by default
    risk.update_month_locks(acct, LOCKING)
    assert "target" in risk.entry_block_reason(acct, LOCKING)
    acct = risk.Account(equity=955_000, peak_equity=1_000_000, month_start_equity=1_000_000)
    assert "Monthly loss limit" in risk.forced_exit_reason(acct, CFG)
    assert "Monthly loss limit" in risk.entry_block_reason(acct, CFG)


def test_monthly_locks_hold_until_the_month_ends():
    """Slipping back under the target, or back inside the loss limit, must not reopen trading."""
    acct = risk.Account(equity=1_012_000, peak_equity=1_012_000, month_start_equity=1_000_000)
    risk.update_month_locks(acct, LOCKING)
    acct.equity = 1_005_000  # gave some back: now below the +1% target
    risk.update_month_locks(acct, LOCKING)
    assert "target" in risk.entry_block_reason(acct, LOCKING)

    acct = risk.Account(equity=959_000, peak_equity=1_000_000, month_start_equity=1_000_000)
    risk.update_month_locks(acct, CFG)
    acct.equity = 961_000  # exit filled a little better than the limit
    assert "loss limit" in risk.entry_block_reason(acct, CFG)

    acct.start_month()
    assert risk.entry_block_reason(acct, CFG) is None


def test_open_price_uses_nothing_from_later_that_day():
    """Changing a day's ETF close must not change that day's open."""
    from fivefactor.data import _read, clean_bars

    etf, index = repair_split_glitches(_read("niftybees")), _read("nifty")
    day = etf.index[1000]
    before = clean_bars(etf, index).loc[day, "open"]
    etf.loc[day, "close"] *= 1.03
    assert clean_bars(etf, index).loc[day, "open"] == pytest.approx(before)


def test_drawdown_breaker_starts_a_cooloff():
    acct = risk.Account(equity=870_000, peak_equity=1_000_000, month_start_equity=880_000)
    assert "Drawdown breaker" in risk.forced_exit_reason(acct, CFG)
    assert acct.cooloff_left == CFG.cooloff_days
    assert "Cooling off" in risk.entry_block_reason(acct, CFG)


def test_max_total_loss_switches_the_system_off():
    acct = risk.Account(equity=790_000, peak_equity=800_000, month_start_equity=800_000)
    assert "switched off" in risk.forced_exit_reason(acct, CFG)
    assert acct.switched_off and risk.entry_block_reason(acct, CFG)


# ---------- backtest mechanics, on a tiny made-up market ----------


def toy_market(closes, opens=None, lows=None):
    idx = pd.bdate_range("2024-01-01", periods=len(closes))
    closes = pd.Series(closes, index=idx, dtype=float)
    opens = pd.Series(opens, index=idx, dtype=float) if opens else closes.shift(1).fillna(closes)
    lows = (
        pd.Series(lows, index=idx, dtype=float)
        if lows
        else pd.concat([opens, closes], axis=1).min(axis=1) - 0.2
    )
    highs = pd.concat([opens, closes], axis=1).max(axis=1) + 0.2
    return pd.DataFrame({"open": opens, "high": highs, "low": lows, "close": closes})


def toy_factors(market, values):
    return pd.DataFrame({f: values for f in FACTORS}, index=market.index, dtype=float)


TOY = replace(CFG, atr_days=2, smooth_days=1, monthly_target=1.0, cost_per_side=0.001)


def test_order_fills_at_next_open_with_costs():
    market = toy_market([100, 100, 100, 101, 102, 103])
    factors = toy_factors(market, [-1, -1, 1, 1, 1, 1])  # first BUY decision at close of day 2
    result = run_backtest(
        market, factors, TOY, str(market.index[0].date()), str(market.index[-1].date())
    )
    trade = result.trades[0]
    assert trade.entry_date == str(market.index[3].date())  # filled the day AFTER the signal
    assert trade.entry_price == pytest.approx(market["open"].iloc[3] * 1.001)
    assert result.exposure.iloc[2] == 0  # not invested on the signal day itself


def test_close_only_stop_ignores_a_freak_print_but_acts_on_a_real_fall():
    # Day 5 crashes to 80 for a moment and closes back at 100; day 6 closes at 90 for real.
    closes = [100, 100, 100, 100, 100, 100, 90, 90]
    market = toy_market(closes, lows=[99.8] * 5 + [80, 89, 89])
    factors = toy_factors(market, [-1, -1, 1, 1, 1, 1, 1, 1])
    span = str(market.index[0].date()), str(market.index[-1].date())
    trade = run_backtest(market, factors, TOY, *span).trades[0]
    assert trade.exit_reason == "Stop-loss hit at the close"
    assert trade.exit_date == str(market.index[7].date())  # sold at the open AFTER the bad close
    old_rule = replace(TOY, stop_on_close=False)
    assert run_backtest(market, factors, old_rule, *span).trades[0].exit_date == str(
        market.index[5].date()  # the intraday stop sold into the freak print
    )


def test_gap_through_stop_fills_at_the_open_not_the_stop():
    closes = [100, 100, 100, 100, 100, 90]
    market = toy_market(closes, opens=[100, 100, 100, 100, 100, 91], lows=[99.8] * 5 + [89])
    factors = toy_factors(market, [-1, -1, 1, 1, 1, 1])
    result = run_backtest(
        market,
        factors,
        replace(TOY, stop_on_close=False),  # the intraday stop, kept as a what-if
        str(market.index[0].date()),
        str(market.index[-1].date()),
    )
    trade = result.trades[0]
    assert "gapped" in trade.exit_reason
    assert trade.initial_stop > 91  # the stop was above the open...
    assert trade.exit_price == pytest.approx(91 * 0.999)  # ...but we only got the open
    assert trade.pnl_pct_equity < -TOY.risk_per_trade  # so the loss exceeds the plan


def test_staying_out_keeps_coins_untouched():
    market = toy_market([100, 90, 80, 70, 60, 50])
    result = run_backtest(market, toy_factors(market, [-1] * 6), TOY, "2024-01-01", "2024-01-31")
    assert not result.trades
    assert (result.equity == TOY.starting_coins).all()


def test_equity_matches_trade_pnl():
    market = load_market()
    result = run_backtest(market, compute_factors(market), CFG, "2018-01-01", "2019-12-31")
    total_pnl = sum(t.pnl for t in result.trades)
    assert result.equity.iloc[-1] == pytest.approx(CFG.starting_coins + total_pnl)


# ---------- settings from the web UI ----------


def test_overrides_are_validated():
    assert with_overrides(CFG, {"risk_per_trade": 0.01}).risk_per_trade == 0.01
    for bad in (
        {"risk_per_trade": 5},
        {"nope": 1},
        {"stop_atr": "2"},
        {"buy_threshold": -0.5},
        {f"w_{f}": 0 for f in FACTORS},
    ):
        with pytest.raises(ValueError):
            with_overrides(CFG, bad)


def test_early_data_has_clean_bars_and_no_attention_score():
    market = load_market(early=True)
    assert market["close"].pct_change().abs().max() < 0.2  # NSE halts the index at 20%
    assert (market["low"] <= market[["open", "close"]].min(axis=1)).all()
    assert (compute_factors(market)["attention"] == 0).all()  # no Wikipedia data: no opinion


def test_claude_picks_the_size_but_code_keeps_the_risk_cap():
    scores = dict.fromkeys(FACTORS, -1.0)  # the formula would hold nothing
    d = decide(scores, CFG, exposure=0.0, size_cap=0.6, call=(1.0, "All clear."))
    assert (d.action, d.target) == (BUY, 0.6)  # Claude asked for 100%, the cap allows 60%
    assert "All clear." in d.reason
    assert decide(scores, CFG, 0.5, 0.6, call=(0.0, "Get out.")).action == SELL


def test_claude_is_shown_scores_only_and_bad_answers_are_refused(monkeypatch):
    days = pd.bdate_range("2020-01-01", periods=30)
    scores = pd.DataFrame(0.5, index=days, columns=list(FACTORS))
    state = agent.blind_state(scores, days[-1], replace(CFG, w_attention=0.0))
    assert set(state) == {"factors", "composite"}  # no date, no price, no ticker
    assert "2020" not in str(state)
    assert state["factors"]["attention"] is None  # a factor without data is hidden, not 0

    good = {"exposure_pct": 75, "conviction": 3, "main_risk": "macro shock", "reason": "Fine."}
    monkeypatch.setattr(agent, "transport", lambda: "cli")
    monkeypatch.setattr(agent, "_ask_cli", lambda system, prompt: good)
    assert agent.ask(state, CFG) == good
    monkeypatch.setattr(agent, "_ask_cli", lambda system, prompt: {**good, "exposure_pct": 300})
    with pytest.raises(agent.AgentUnavailable):  # off the menu: refused, never traded
        agent.ask(state, CFG)
