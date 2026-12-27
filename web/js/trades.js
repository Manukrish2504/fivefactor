// The day inspector and the sortable trade log.

import { actionPill, byId, divergingBar, el, FACTOR_NAMES } from "./dom.js";
import { coins, day, number, percent, signed, signedCoins, signedPercent } from "./format.js";

const COLUMNS = [
  { key: "entry_date", label: "Bought", show: (t) => day(t.entry_date) },
  { key: "exit_date", label: "Sold", show: (t) => day(t.exit_date) },
  { key: "entry_price", label: "Buy price", show: (t) => number(t.entry_price) },
  { key: "exit_price", label: "Sell price", show: (t) => number(t.exit_price) },
  { key: "days_held", label: "Days held", show: (t) => number(t.days_held, 0) },
  { key: "pnl", label: "Profit or loss, DC", show: (t) => gainOrLoss(t.pnl, signedCoins(t.pnl)) },
  { key: "pnl_pct_equity", label: "% of account", show: (t) => signedPercent(t.pnl_pct_equity, 2) },
  { key: "entry_reason", label: "Why it bought", show: (t) => t.entry_reason, isText: true },
  { key: "exit_reason", label: "Why it sold", show: (t) => t.exit_reason, isText: true },
];

let report;
let dayIndex;
let sort = { key: "entry_date", descending: true };

export function renderTrades(newReport) {
  report = newReport;
  const dates = report.decisions.map((decision) => decision.date);
  Object.assign(byId("day-input"), { min: dates[0], max: dates.at(-1) });
  showDay(dates.length - 1);
  drawTradeTable();
}

/** Show the given date, or the last trading day before it if the market was closed. */
export function selectDay(date) {
  const index = report.decisions.findLastIndex((decision) => decision.date <= date);
  showDay(Math.max(0, index));
  const shown = report.decisions[dayIndex].date;
  byId("day-note").textContent = shown === date ? "" : `No trading on ${day(date)}. Showing ${day(shown)}.`;
}

function showDay(index) {
  dayIndex = index;
  const decision = report.decisions[index];
  const account = report.curve[index];
  const isForcedClose = report.trades.some((trade) => trade.exit_reason === "End of test period" && trade.exit_date === decision.date);
  byId("day-note").textContent = "";
  byId("day-input").value = decision.date;
  byId("day-previous").disabled = index === 0;
  byId("day-next").disabled = index === report.decisions.length - 1;
  byId("day-detail").replaceChildren(
    el("div", { class: "day-summary" },
      el("p", { class: "day-headline" }, actionPill(decision.action), ` ${day(decision.date)}`),
      el("p", { class: "day-reason" }, decision.reason),
      isForcedClose ? el("p", { class: "note" }, "The test ends on this day, so the open position is sold at the close to count its result.") : "",
      el("dl", {},
        el("dt", {}, "Closing price"), el("dd", {}, number(decision.close)),
        el("dt", {}, "Account value"), el("dd", {}, coins(account.equity)),
        el("dt", {}, "Invested at the close"), el("dd", {}, percent(account.exposure, 0)))),
    contributions(decision));
}

/** How much each factor added to or took from that day's score. */
function contributions({ contributions: parts, score }) {
  const limit = Math.max(0.2, ...Object.values(parts).map(Math.abs));
  const row = (name, value) => el("div", { class: "contribution" },
    el("span", {}, name), divergingBar(value, limit), el("span", {}, signed(value)));
  return el("div", { class: "contributions" },
    el("h3", {}, "What each factor added to the score"),
    ...Object.entries(parts).map(([factor, value]) => row(FACTOR_NAMES[factor], value)),
    el("div", { class: "contribution contribution-total" },
      el("span", {}, "Composite score"), el("span"), el("span", {}, signed(score))));
}

function drawTradeTable() {
  const direction = sort.descending ? -1 : 1;
  const trades = report.trades.toSorted((a, b) =>
    direction * (a[sort.key] < b[sort.key] ? -1 : a[sort.key] > b[sort.key] ? 1 : 0));
  byId("trade-count").textContent = `Trade log: all ${trades.length} trades`;
  byId("trade-table").replaceChildren(el("table", { class: "trade-log" },
    el("thead", {}, el("tr", {}, ...COLUMNS.map(sortHeader))),
    el("tbody", {}, ...trades.map((trade) => el("tr", {}, ...COLUMNS.map((column) =>
      el("td", { class: column.isText ? "reason" : "" }, column.show(trade))))))));
}

function sortHeader(column) {
  const isSorted = sort.key === column.key;
  const arrow = isSorted ? (sort.descending ? " ↓" : " ↑") : "";
  return el("th", {
    scope: "col",
    class: column.isText ? "reason" : "",
    "aria-sort": isSorted ? (sort.descending ? "descending" : "ascending") : "none",
  }, el("button", { type: "button", "data-sort": column.key, onclick: () => sortBy(column.key) }, column.label + arrow));
}

function sortBy(key) {
  sort = { key, descending: sort.key === key ? !sort.descending : true };
  drawTradeTable();
  document.querySelector(`[data-sort="${key}"]`).focus(); // the header was redrawn
}

function gainOrLoss(value, text) {
  return el("span", { class: value < 0 ? "loss-text" : "gain-text" }, text);
}

byId("day-previous").addEventListener("click", () => showDay(dayIndex - 1));
byId("day-next").addEventListener("click", () => showDay(dayIndex + 1));
byId("day-input").addEventListener("change", (event) => event.target.value && selectDay(event.target.value));
