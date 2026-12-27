// Trades: every trade on a timeline and in a list, and the reason for each order inside the chosen one.

import { bar, chip, el, head, icon, periodPicker, svg } from "./dom.js";
import { FACTORS, FACTOR_NAMES, day, number, signed, why } from "./format.js";

let chosen = { key: "", trade: 0, step: 0 }; // which trade and which of its orders; reset when `key` changes
let listScroll = 0; // how far the trade list is scrolled, kept across redraws

/** The buy and sell decisions that make up one trade, from the one that opened it to the one that closed it. */
function ordersIn(report, trade) {
  const orders = report.decisions.filter((d) => d.action === "BUY" || d.action === "SELL");
  const opening = orders.findLast((d) => d.action === "BUY" && d.date < trade.entry_date);
  return orders.filter((d) => d.date >= (opening?.date ?? trade.entry_date) && d.date < trade.exit_date);
}

/** Start on the trade that holds view.day (when coming from the chart), else on the biggest winner. */
function choose(view) {
  const key = view.trader + view.period + (view.day ?? "");
  if (chosen.key === key) return;
  const { trades } = view.report;
  chosen = { key, trade: trades.reduce((best, trade, i) => (trade.pnl > trades[best].pnl ? i : best), 0), step: 0 };
  if (view.day) {
    chosen.trade = Math.max(0, trades.findLastIndex((trade) => trade.entry_date <= view.day));
    chosen.step = Math.max(0, ordersIn(view.report, trades[chosen.trade]).findLastIndex((d) => d.date <= view.day));
  }
}

export function tradesScreen(view) {
  const { trades, period } = view.report;
  if (!trades.length) return head("No trades", "The system stayed out for the whole period.", periodPicker(view));
  choose(view);
  const pick = (trade, step = 0) => { chosen = { ...chosen, trade, step }; view.redraw(); };
  const start = Date.parse(period.start), span = Date.parse(period.end) - start;
  const across = (date) => 1.6 + ((Date.parse(date) - start) / span) * 96.8; // percent along the timeline

  const ticks = [];
  for (let year = Number(period.start.slice(0, 4)) + 1; year <= Number(period.end.slice(0, 4)); year++) {
    ticks.push(el("span", { style: `left:${across(`${year}-01-01`)}%` }, String(year)));
  }
  const lane = el("div", { class: "card lane", role: "group", "aria-label": "Every trade in time order" },
    ...trades.map((trade, i) => {
      const label = `${day(trade.entry_date)} to ${day(trade.exit_date)}, ${signed(trade.pnl, 0)} coins`;
      return el("button", { type: "button", class: trade.pnl < 0 ? "down" : "up", "aria-pressed": String(i === chosen.trade), "aria-label": label, title: label,
        style: `left:${across(trade.entry_date)}%;width:calc(${across(trade.exit_date) - across(trade.entry_date)}% - 2px)`, onclick: () => pick(i) });
    }),
    ...ticks);

  const result = (value) => (value < 0 ? "lose" : "gain");
  const list = el("section", { class: "card list scrolls", "aria-label": "Trade log" }, el("table", { class: "log" },
    el("thead", {}, el("tr", {}, ...["Bought", "Days held", "Result, coins", "Of account"].map((name) => el("th", { scope: "col" }, name)))),
    el("tbody", {}, ...trades.map((trade, i) => el("tr", { "aria-selected": String(i === chosen.trade), onclick: () => pick(i) },
      el("td", {}, el("button", { type: "button" }, day(trade.entry_date))),
      el("td", {}, String(trade.days_held)),
      el("td", { class: result(trade.pnl) }, signed(trade.pnl, 0)),
      el("td", { class: result(trade.pnl) }, `${signed(trade.pnl_pct_equity * 100, 1)}%`))))));

  list.addEventListener("scroll", () => { listScroll = list.scrollTop; });
  requestAnimationFrame(() => { // once on the page: stay where the reader was, but keep the chosen row in sight
    const row = list.querySelector('[aria-selected="true"]');
    list.scrollTop = listScroll;
    if (row.offsetTop < list.scrollTop + 40 || row.offsetTop + row.offsetHeight > list.scrollTop + list.clientHeight) {
      list.scrollTop = row.offsetTop - list.clientHeight / 2;
    }
  });

  const won = trades.filter((trade) => trade.pnl > 0).length;
  return [
    head(`${trades.length} trades, ${won} winners`, "Blue won, orange lost. Pick one to see the reason for every order.", periodPicker(view)),
    lane,
    el("div", { class: "trades" }, list, detail(view, trades[chosen.trade], pick)),
  ];
}

/** One trade: bought, sold, result; then each order in it with its reason and factor scores. */
function detail(view, trade, pick) {
  const orders = ordersIn(view.report, trade);
  const step = Math.min(chosen.step, orders.length - 1), order = orders[step];
  const from = Math.round(order.held * 100), to = Math.round(order.target * 100);
  const verb = order.action === "BUY" ? (step ? "Bought more" : "Bought") : to === 0 ? "Sold all" : "Sold some";
  const lead = order.reason.startsWith("Claude") ? "Claude: " : order.reason.startsWith("Score") ? `A score of ${signed(order.score)} asks for ${to}%. ` : "";
  const parts = FACTORS.map((key) => order.contributions[key]);
  const widest = Math.max(0.2, ...parts.map(Math.abs));
  const arrow = (label, path, target, disabled) => el("button", { type: "button", class: "go icon", "aria-label": label, disabled, onclick: () => pick(chosen.trade, target) }, icon(path));
  return el("section", { class: "card move", "aria-label": "Why it traded", "aria-live": "polite" },
    el("div", { class: "route" },
      el("div", {}, el("small", {}, "Bought"), el("b", {}, day(trade.entry_date)), el("small", {}, `at ${number(trade.entry_price)}`)),
      svg("svg", { width: 28, height: 16, viewBox: "0 0 28 16", fill: "none", stroke: "#4a5565", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" }, svg("path", { d: "M2 8h23M19 2l6 6-6 6" })),
      el("div", {}, el("small", {}, "Sold"), el("b", {}, day(trade.exit_date)), el("small", {}, `at ${number(trade.exit_price)}, after ${trade.days_held} days`)),
      el("div", {}, el("small", {}, "Result"), el("b", { class: trade.pnl < 0 ? "lose" : "gain" }, `${signed(trade.pnl, 0)} DC`), el("small", {}, `${signed(trade.pnl_pct_equity * 100, 1)}% of account`))),
    el("div", { class: "tools", style: "margin:18px 0 12px" },
      el("div", { style: "display:flex;align-items:center;gap:12px" }, chip(verb, order.action === "BUY" ? "chip" : "chip warn"), el("strong", { style: "font-size:17px;font-weight:650" }, day(order.date))),
      el("div", { style: "display:flex;align-items:center;gap:10px" }, el("span", { class: "soft" }, `Order ${step + 1} of ${orders.length}`),
        arrow("Earlier order", "M11 4L6 9l5 5", step - 1, step === 0), arrow("Later order", "M7 4l5 5-5 5", step + 1, step === orders.length - 1))),
    el("p", { class: "plan", style: "font-size:21px" }, `Go from ${from}% to ${to}% invested.`),
    el("p", { style: "margin-top:8px;max-width:68ch;min-height:46px;color:#344054" }, lead + why(order.reason)),
    el("div", { style: "margin-top:auto;padding-top:14px" },
      el("h2", { style: "font-size:15px;margin-bottom:6px" }, "What each factor added to the score that day"),
      ...FACTORS.map((key, i) => el("div", { class: "part" }, el("span", {}, FACTOR_NAMES[key]), bar(parts[i], widest), el("span", { class: "num" }, signed(parts[i])))),
      el("div", { class: "part", style: "border-top:1px solid #dce4f7;margin-top:6px;padding-top:10px" }, el("strong", {}, "Score"), el("span"), el("strong", { class: "num" }, signed(order.score)))));
}
