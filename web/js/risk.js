// Risk: the four loss limits on one shared scale with what actually happened, and the caveats.

import { chip, el, head, periodPicker } from "./dom.js";
import { number, percent, signedPercent } from "./format.js";

const SCALE_END = 0.27; // right edge of every meter, leaving room past the 20% limit
const TIMES = (count) => (count === 1 ? "once" : count === 2 ? "twice" : `${count} times`);

export function riskScreen(view) {
  const limits = limitRows(view.report);
  const over = limits.filter((limit) => limit.actual > limit.limit).length;
  return [
    head(over ? `Losses ran past ${["", "one", "two", "three", "all four"][over]} of the four limits.${over < 4 && limits[3].actual <= limits[3].limit ? " The last one held." : ""}` : "All four limits held.",
      "Each limit is wider than the last. If losses get past one, the next steps in. Code enforces them all, whoever decides.",
      periodPicker(view)),
    el("div", { class: "risk" },
      el("section", { class: "card", "aria-label": "Four loss limits" }, el("ol", {}, ...limits.map(limitRow))),
      el("section", { class: "card", "aria-label": "What this cannot tell you", style: "display:flex;flex-direction:column" },
        el("h2", {}, "What this cannot tell you"),
        el("p", { class: "soft", style: "margin-bottom:8px" }, "Read these before trusting any number here"),
        el("div", { class: "caveats scrolls", style: "flex:1 1 0;min-height:440px;margin-right:-10px;padding-right:10px" },
          ...caveats(view).map(([title, text], i) => el("details", { name: "caveat", open: i === 0 }, el("summary", {}, title), el("p", {}, text)))))),
  ];
}

function limitRows({ config, stats, trades, curve, decisions }) {
  const overPlan = trades.filter((trade) => trade.pnl_pct_equity < -config.risk_per_trade).length;
  const lowest = Math.max(0, 1 - Math.min(...curve.map((point) => point.equity)) / config.starting_coins);
  const monthsStopped = new Set(decisions.filter((d) => d.reason.startsWith("Monthly loss limit")).map((d) => d.date.slice(0, 7))).size;
  const breakerTrips = decisions.filter((d) => d.reason.startsWith("Drawdown breaker")).length;
  return [
    { name: "One trade", limit: config.risk_per_trade, actual: -stats.worst_trade_pct,
      rule: `Size each position so that hitting the stop costs about ${percent(config.risk_per_trade, 0)} of the account.`,
      outcome: `Worst trade lost ${percent(-stats.worst_trade_pct)}. ${overPlan} of ${stats.trades} lost more than planned.` },
    { name: "One month", limit: config.monthly_loss_limit, actual: -stats.worst_month,
      rule: `Down ${percent(config.monthly_loss_limit, 0)} in a month: sell, and wait for the next month.`,
      outcome: `Worst month was ${signedPercent(stats.worst_month)}. The limit stepped in during ${monthsStopped} of ${stats.months} months.` },
    { name: "Fall from the peak", limit: config.drawdown_breaker, actual: stats.max_drawdown,
      rule: `Down ${percent(config.drawdown_breaker, 0)} from the high: sell, and sit out ${config.cooloff_days} trading days.`,
      outcome: `Worst fall was ${percent(stats.max_drawdown)}. The breaker tripped ${TIMES(breakerTrips)}.` },
    { name: "Total loss", limit: config.max_total_loss, actual: lowest,
      rule: `Down ${percent(config.max_total_loss, 0)} from the starting coins: switch off until a person restarts it.`,
      outcome: lowest > 0 ? `At its lowest the account was ${percent(lowest)} below its start.` : "The account never closed below where it started." },
  ];
}

function limitRow({ name, rule, limit, actual, outcome }) {
  const isOver = actual > limit, at = `${(limit / SCALE_END) * 100}%`;
  return el("li", { class: "limit" },
    el("div", {}, el("h2", {}, name), el("p", { class: "soft", style: "margin-top:4px" }, rule)),
    el("div", {},
      el("div", { class: "meter", role: "img", "aria-label": `${name}: limit ${percent(limit, 0)}, actual ${percent(actual)}` },
        el("span", { class: "room", style: `width:${at}` }),
        el("span", { class: isOver ? "got over" : "got", style: `transform:scaleX(${(Math.min(actual, SCALE_END) / SCALE_END).toFixed(4)})` }),
        el("span", { class: "line", style: `left:${at}` }, `${percent(limit, 0)} limit`)),
      el("p", { style: "display:flex;align-items:baseline;gap:10px;font-size:14px" },
        chip(isOver ? "Overshot" : "Held", isOver ? "chip warn" : "chip"), el("span", {}, outcome))));
}

/** Limits of the whole exercise. Numbers that the reports hold are read from them; the rest are history. */
function caveats({ reports }) {
  const formula = reports.rules.holdout, [low, high] = formula.sharpe_interval;
  const [system, , same] = formula.comparison;
  return [
    ["Six years cannot prove skill", `The formula's likely Sharpe range on the final test, ${number(low)} to ${number(high)}, includes zero. The result could be luck.`],
    ["The timing added no return", `Always holding the same share of the index made ${percent(same.cagr)} a year against the formula's ${percent(system.cagr)}. The formula beat 85 of 200 runs with its timing shuffled, Claude 62 of 200. What the system offers is a smaller position in rough markets.`],
    ["The final test is a second look", "The first, blind run gave +4.06% a year for the formula and +0.42% for Claude. It showed the old stop selling into a flash crash, so the stop now fires only at the close."],
    ["Claude matched the formula, not more", "Asked again, Claude gave the same answer on 120 of 120 random days, but changed it on 5 of 24 borderline days. The backtest replays one saved set of answers."],
    ["A stop is not a guarantee", "It waits for the close, then sells at the next open. A real fall runs until then, so a trade can lose more than planned."],
    ["It can only own or not own", "It never bets on falls. In a long decline the best it can do is sit out."],
    ["One instrument", "Everything here is the NIFTY 50, through the NIFTYBEES ETF. The final test uses the index itself, because early ETF prices are patchy."],
    ["Idle money earns nothing", "Real cash would earn some interest while the system waits."],
    ["About 170 backtests came first", "All on the design period. Trying more settings makes a lucky result more likely."],
    ["Today's costs, every year", `The current ${percent(formula.config.cost_per_side, 3)} per side is applied to all years, though past rates differed.`],
  ];
}
