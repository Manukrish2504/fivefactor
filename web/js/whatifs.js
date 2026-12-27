// "Did each piece help?": every what-if run, grouped, with the Sharpe change as a small bar.

import { byId, divergingBar, el, FACTOR_NAMES, table, tableRow } from "./dom.js";
import { judgeRemoval, number, percent, signed } from "./format.js";

const GROUP_NOTES = {
  "Leave one factor out": "Remove one factor, keep the other four.",
  "One factor alone": "Trade on a single factor. Shows how much the mix matters.",
  "Decision engine": "Swap in the simpler engine from earlier versions.",
  "Risk rules": "Switch off or soften a safety rule.",
  "Trading costs": "Same rules, cheaper or dearer trading.",
};

export function renderWhatIfs(report) {
  const groups = Map.groupBy(report.what_ifs, (row) => row.group);
  const whatIfs = table(
    "Results when one thing is changed",
    ["What changed", "Sharpe change", "Sharpe ratio", "Return per year", "Worst fall", "Trades", "Was that piece useful?"],
    [["Full system, nothing changed", "", number(report.stats.sharpe), percent(report.stats.cagr), percent(report.stats.max_drawdown), number(report.stats.trades, 0), ""]]);
  for (const [name, rows] of groups) whatIfs.append(groupBody(name, rows));
  byId("what-if-table").replaceChildren(whatIfs, el("p", { class: "note" }, "Bars are scaled within each group, so compare lengths inside a group and numbers across groups."));
}

function groupBody(name, rows) {
  const limit = Math.max(...rows.map((row) => Math.abs(row.sharpe_change)));
  return el("tbody", {},
    el("tr", { class: "group-row" },
      el("th", { colspan: 7, scope: "rowgroup" }, name, el("small", {}, GROUP_NOTES[name] ?? ""))),
    ...rows.map((row) => tableRow([
      rowLabel(row.name) + (row.note ? ` (${row.note})` : ""),
      el("span", { class: "bar-with-number" }, divergingBar(row.sharpe_change, limit), signed(row.sharpe_change)),
      number(row.sharpe), percent(row.cagr), percent(row.max_drawdown), number(row.trades, 0),
      row.note ? "Not tested" : isRemoval(row) ? judgeRemoval(row.sharpe_change).word : "",
    ])));
}

/** Rows that take a piece away can be judged; the others are only comparisons. */
const isRemoval = (row) => /^(without|no) /.test(row.name);

/** "without macro" -> "Without macro pressure"; other names only get a capital letter. */
function rowLabel(name) {
  const factor = Object.keys(FACTOR_NAMES).find((key) => name.split(" ").includes(key) && /^without | only$/.test(name));
  const text = factor ? name.replace(factor, FACTOR_NAMES[factor].toLowerCase()) : name;
  return text[0].toUpperCase() + text.slice(1);
}
