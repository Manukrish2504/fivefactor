// Backtest: one headline, a chart with five views, and the comparison with simpler choices.

import { lineChart } from "./chart.js";
import { bar, chip, el, head, periodPicker, segmented } from "./dom.js";
import { FACTORS, FACTOR_NAMES, capital, day, judge, lakhs, number, percent, signed } from "./format.js";

const BLUE = "#0049ff", ORANGE = "#d67a00";
const VIEWS = [["account", "Account"], ["falls", "Falls"], ["months", "Months"], ["years", "Years"], ["helped", "What helped"]];
const GROUPS = [["Leave one factor out", "Factors"], ["One factor alone", "One alone"], ["Candidate factor: insider buying", "Insider buying"], ["Decision engine", "Engine"], ["Risk rules", "Risk rules"], ["Trading costs", "Costs"]];
const GROUP_NOTES = {
  "Leave one factor out": "Take one factor away and run it all again. The bar is the change in Sharpe: if it drops, that factor was earning its place.",
  "One factor alone": "Trade on a single factor. Bars show how its Sharpe differs from all of them together.",
  "Candidate factor: insider buying": "A sixth factor we tested and left out: how many companies' insiders are buying, from NSE's public register. Each row gives it one factor's seat. Every swap lowered the Sharpe ratio, so it did not earn a place. The register starts in late 2015 and stops in April 2026.",
  "Decision engine": "Swap in the simpler engine from earlier versions.",
  "Risk rules": "Switch off or soften one safety rule.",
  "Trading costs": "The same rules, with cheaper or dearer trading.",
};
const PERIOD_NOTES = {
  holdout: "Older prices the rules were not designed on. This is a second look: the first run led to one change, a stop that only fires at the close. It uses four factors, because Wikipedia data starts in 2015.",
  dev: "Every rule was chosen while looking at these years, so expect them to flatter the system. Trust the final test more.",
};
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

let shown = "account"; // which chart view
let group = GROUPS[0][0]; // which what-if group
let readDate = null; // the day under the chart's reader

export function backtestScreen(view) {
  const [system, hold] = view.report.comparison;
  const body = { account: lines, falls: lines, months, years, helped }[shown](view);
  const isLine = shown === "account" || shown === "falls";
  return [
    head(`Made ${percent(system.cagr)} a year, against ${percent(hold.cagr)} for just holding the index.`, PERIOD_NOTES[view.period], periodPicker(view)),
    el("div", { class: "split" },
      el("section", { class: "card", "aria-label": "Results in detail" },
        el("div", { class: "tools" },
          segmented("What to show", VIEWS, shown, (next) => { shown = next; view.redraw(); }),
          isLine && el("button", { type: "button", class: "go", style: "min-height:40px", onclick: () => view.set({ screen: "trades", day: readDate }) }, "See this day's trade")),
        body),
      el("div", { class: "stack" }, compare(view), numbers(view))),
  ];
}

/** Account value, or the fall from the latest high, for the system and for holding the index. */
function lines(view) {
  const falls = shown === "falls", curve = view.report.curve;
  let peak = 0;
  const benchFall = curve.map((point) => { peak = Math.max(peak, point.benchmark); return (point.benchmark / peak - 1) * 100; });
  const mine = curve.map((point) => (falls ? -Math.abs(point.drawdown) * 100 : point.equity));
  const theirs = falls ? benchFall : curve.map((point) => point.benchmark);
  const show = (value) => (falls ? `${number(value, 1)}%` : lakhs(value));
  const readout = ["day", "mine", "theirs"].map(() => el("strong"));
  readout[0].style.minWidth = "104px";
  return el("div", {},
    el("div", { class: "legend" }, readout[0],
      el("span", {}, el("i"), `${view.traderName} `, readout[1]),
      el("span", {}, el("i", { class: "b" }), "Hold the index ", readout[2])),
    lineChart({
      series: [{ values: theirs, color: ORANGE }, { values: mine, color: BLUE }],
      dates: curve.map((point) => point.date),
      format: (value) => (falls ? `${number(value, 0)}%` : value ? `${Number((value / 1e5).toFixed(1))}L` : "0"),
      label: "Day to read",
      onRead(i) {
        readDate = curve[i].date;
        readout[0].textContent = day(readDate);
        readout[1].textContent = show(mine[i]);
        readout[2].textContent = show(theirs[i]);
        return `${day(readDate)}: ${view.traderName} ${show(mine[i])}, holding the index ${show(theirs[i])}`;
      },
    }));
}

/** A calendar of monthly returns: blue made money, orange lost, darker is bigger. */
function months({ report }) {
  const { stats, monthly, yearly, config } = report;
  const byMonth = new Map(monthly.map((month) => [month.month, month.ret]));
  const shade = (ret) => {
    const depth = [0.005, 0.015, 0.03].filter((step) => Math.abs(ret) >= step).length;
    return (ret < 0 ? ["#f4f6fb", "#fdebe2", "#f6bfa5", "#bd3f0b"] : ["#f4f6fb", "#dfe8ff", "#a9c0ff", "#0049ff"])[depth] + (depth === 3 ? ";color:#fff" : "");
  };
  const height = yearly.length > 8 ? 37 : 54;
  return el("div", {},
    el("p", { class: "soft", style: "margin-bottom:10px" },
      `Return in percent. ${stats.months_hit_target} of ${stats.months} months reached the ${percent(config.monthly_target, 0)} target, and ${stats.months_positive} made money.`),
    el("div", { class: "sweep" }, el("table", { class: "heat" },
      el("thead", {}, el("tr", {}, el("th", { scope: "col", style: "width:48px;text-align:left" }, "Year"), ...MONTHS.map((name) => el("th", { scope: "col" }, name)), el("th", { scope: "col" }, "Year"))),
      el("tbody", {}, ...yearly.map(({ year, ret }) => el("tr", {},
        el("th", { scope: "row", style: "text-align:left" }, String(year)),
        ...MONTHS.map((_, m) => {
          const value = byMonth.get(`${year}-${String(m + 1).padStart(2, "0")}`);
          return value === undefined ? el("td", { style: `height:${height}px` }) : el("td", { style: `height:${height}px;background:${shade(value)}` }, signed(value * 100, 1));
        }),
        el("td", { class: "yt" }, signed(ret * 100, 1))))))));
}

function years({ report, traderName }) {
  const top = Math.max(...report.yearly.flatMap((year) => [Math.abs(year.ret), Math.abs(year.benchmark)]));
  return el("div", {},
    el("div", { class: "legend", style: "margin-bottom:10px" }, el("span", {}, el("i"), traderName), el("span", {}, el("i", { class: "b" }), "Hold the index")),
    ...report.yearly.map((year) => el("div", { class: "yr" },
      el("b", {}, String(year.year)),
      bar(year.ret, top, BLUE), el("span", { class: "num" }, `${signed(year.ret * 100, 1)}%`),
      bar(year.benchmark, top, ORANGE), el("span", { class: "num", style: "font-weight:450" }, `${signed(year.benchmark * 100, 1)}%`))));
}

/** Each rule or factor changed on its own, and what that did to the Sharpe ratio. */
function helped(view) {
  const rows = view.reports.rules[view.period].what_ifs.filter((row) => row.group === group);
  const widest = Math.max(...rows.map((row) => Math.abs(row.sharpe_change)), 0.01);
  return el("div", {},
    el("div", { class: "tools", style: "margin-bottom:14px" }, segmented("Kind of change", GROUPS, group, (next) => { group = next; view.redraw(); }, "sm")),
    el("p", { class: "soft", style: "margin-bottom:12px" }, GROUP_NOTES[group] + (view.trader === "claude" ? " These tests change the formula, not Claude." : "")),
    ...rows.map((row) => {
      const factor = FACTORS.find((key) => row.name.split(" ").includes(key));
      const removed = factor && row.name.startsWith("without ");
      const name = removed ? FACTOR_NAMES[factor]
        : capital(factor ? row.name.replace(factor, FACTOR_NAMES[factor].toLowerCase()) : row.name).replace(/ \((version 1 rule|rule up to version 3)\)/, "");
      // Only "take it away" tests say whether a piece helped; the rest are comparisons.
      const verdict = row.note ? { word: "Not tested", style: "chip flat" } : /^(without|no) /.test(row.name) ? judge(row.sharpe_change) : null;
      return el("div", { class: "wi" },
        el("span", {}, el("strong", { style: "font-weight:600" }, name),
          el("small", { style: "display:block" }, row.note ? capital(row.note) : `${removed ? "Without it: " : ""}${percent(row.cagr)} a year, worst fall ${percent(row.max_drawdown)}`)),
        bar(row.note ? 0 : row.sharpe_change, widest),
        el("span", { class: "num" }, row.note ? "–" : signed(row.sharpe_change)),
        el("span", {}, verdict && chip(verdict.word, verdict.style)));
    }));
}

function compare({ report, traderName, trader }) {
  const names = [traderName, "Hold the index", `Always ${percent(report.comparison[2].exposure, 0)} invested`, trader === "claude" ? "Formula" : "Claude"];
  const best = Math.max(...report.comparison.map((row) => row.cagr));
  return el("section", { class: "card", "aria-label": "Against simpler choices" },
    el("h2", {}, "Against simpler choices"),
    el("p", { class: "soft" }, "Return per year, and the worst fall on the way"),
    el("div", { class: "cmp" }, ...report.comparison.map((row, i) => el("div", {},
      el("div", { class: "n" }, el("strong", { style: `font-weight:${i ? 450 : 650}` }, names[i]), el("span", {}, percent(row.cagr))),
      el("div", { class: "track" },
        el("i", { class: i ? "" : "me", style: `transform:scaleX(${Math.max(0, row.cagr / best).toFixed(3)})` }),
        el("small", { style: "text-align:right" }, `fell ${percent(row.max_drawdown)}`))))));
}

function numbers({ report }) {
  const { stats, sharpe_interval: [low, high] } = report;
  const facts = [
    ["Return for the bumps (Sharpe)", number(stats.sharpe)],
    ["Its likely range", `${number(low)} to ${number(high)}`],
    ["Trades won", `${Math.round(stats.win_rate * stats.trades)} of ${stats.trades}`],
    ["Rupees won per rupee lost", number(stats.profit_factor)],
    ["Money at work", percent(stats.exposure, 0)],
    ["Costs, already taken off", `₹${number(stats.total_costs, 0)}`],
  ];
  return el("section", { class: "card", style: "flex:1", "aria-label": "The numbers" },
    el("h2", {}, "The numbers"),
    el("dl", { class: "facts" }, ...facts.flatMap(([name, value]) => [el("dt", {}, name), el("dd", {}, value)])));
}
