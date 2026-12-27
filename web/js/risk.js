// Risk section: the four loss limits on one shared scale, with what actually happened.

import { byId, el } from "./dom.js";
import { number, percent, signedPercent } from "./format.js";

const SCALE_END = 0.25; // right edge of the ladder, leaving room for the 20% label

export function renderRisk(report) {
  byId("risk-ladder").replaceChildren(...rungs(report).map(rungRow));
  byId("risk-facts").replaceChildren(...facts(report));
}

function rungs({ config, stats, trades, curve, decisions }) {
  const overPlan = trades.filter((trade) => trade.pnl_pct_equity < -config.risk_per_trade).length;
  const lowest = Math.min(...curve.map((point) => point.equity));
  const monthsStopped = new Set(decisions
    .filter((d) => d.reason.startsWith("Monthly loss limit"))
    .map((d) => d.date.slice(0, 7))).size;
  const breakerTrips = decisions.filter((d) => d.reason.startsWith("Drawdown breaker")).length;
  return [
    {
      name: "One trade",
      rule: `Cap the position so that hitting the stop costs about ${percent(config.risk_per_trade, 0)} of the account.`,
      limit: config.risk_per_trade,
      actual: -stats.worst_trade_pct,
      outcome: `Worst trade lost ${percent(-stats.worst_trade_pct, 2)}. ${overPlan} of ${stats.trades} trades lost more than planned: `
        + "the stop acts on the closing price and sells at the next open, so a fall within the day or overnight goes past it.",
    },
    {
      name: "One month",
      rule: `Down ${percent(config.monthly_loss_limit, 0)} in a month: sell, and stop trading until next month.`,
      limit: config.monthly_loss_limit,
      actual: -stats.worst_month,
      outcome: `Worst month was ${signedPercent(stats.worst_month, 2)}. ${monthsStopped ? `Months in which it stopped trading: ${monthsStopped}.` : "The limit was never needed."}`
        + (-stats.worst_month > config.monthly_loss_limit ? " Limits are checked at the close, so one very bad day can overshoot." : ""),
    },
    {
      name: "Fall from the peak",
      rule: `Down ${percent(config.drawdown_breaker, 0)} from the high: sell, and sit out ${config.cooloff_days} trading days.`,
      limit: config.drawdown_breaker,
      actual: stats.max_drawdown,
      outcome: `Worst fall was ${percent(stats.max_drawdown, 2)}. ${breakerTrips ? `Times the breaker tripped: ${breakerTrips}.` : "The breaker never tripped."}`,
    },
    {
      name: "Total loss",
      rule: `Down ${percent(config.max_total_loss, 0)} from the starting coins: switch off until a person restarts it.`,
      limit: config.max_total_loss,
      actual: Math.max(0, 1 - lowest / config.starting_coins),
      outcome: `At its lowest the account was ${percent(Math.max(0, 1 - lowest / config.starting_coins), 2)} below where it started.`,
    },
  ];
}

function rungRow({ name, rule, limit, actual, outcome }, index) {
  const across = (value) => `${(Math.min(value, SCALE_END) / SCALE_END) * 100}%`;
  const isOver = actual > limit;
  return el("li", {},
    el("span", { class: "badge", "aria-hidden": "true" }, String(index + 1)),
    el("div", { class: "rung-rule" }, el("h3", {}, name), el("p", {}, rule)),
    el("div", { class: "rung-result" },
      el("div", { class: "meter", "aria-hidden": "true" },
        el("span", { class: "meter-allowed", style: `width:${across(limit)}` }),
        el("span", { class: `meter-actual ${isOver ? "over" : ""}`, style: `width:${across(actual)}` }),
        el("span", { class: "meter-limit", style: `left:${across(limit)}` }, `${percent(limit, 0)} ${index === 0 ? "plan" : "limit"}`)),
      el("p", {}, el("strong", {}, isOver ? "! Over. " : "✓ Within. "), outcome)));
}

function facts({ config, stats, trades }) {
  const stopOuts = trades.filter((trade) => trade.exit_reason.startsWith("Stop-loss hit"));
  const items = [
    ["The stop is a safety net, not the exit",
      `Each trade starts with a stop ${number(config.stop_atr, 1)} ATR below the first buy price (ATR is the average daily price range, here over ${config.atr_days} days). It does not move, and it fires only when the market closes below it. Normal exits come from the score: as it falls, the position is cut in steps. After a stop-out the system waits ${config.reentry_wait_days} trading days before buying again.`],
    [`${stopOuts.length} of ${trades.length} trades ended at the stop`,
      "Up to version 3 the stop fired the moment the price touched it. On 5 October 2012 a mistaken order crashed the index 16% for a few minutes, and a stop like that sold at the bottom. A close-only stop ignores such a print, but it lets a real fall run until the close: a stop is a trigger, not a guarantee. An earlier version also trailed the stop up behind the price; it kept selling into dips that recovered, so it was dropped."],
    [`The monthly target is ${signedPercent(config.monthly_target, 0)}`,
      `${stats.months_hit_target} of ${stats.months} months finished at or above it. Version 1 stopped trading for the rest of a month once the target was hit. That sat out the best months, so the target is now a yardstick only.`],
  ];
  return items.map(([title, text]) => el("div", {}, el("h3", {}, title), el("p", {}, text)));
}
