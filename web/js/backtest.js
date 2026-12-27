// The backtest section: verdict, stat tiles, equity and drawdown chart, benchmark table,
// monthly heatmap and yearly bars, all for the selected period.

import { byId, divergingBar, el, table, tableRow } from "./dom.js";
import { coins, day, millions, number, percent, signedPercent } from "./format.js";
import { lineChart } from "./charts.js";

const PERIOD_NOTES = {
  dev: "Design period: every rule and setting was chosen while looking at these years, so expect them to flatter the system.",
  holdout: "Final test: older data, downloaded only after the version 3 rules were frozen. These figures are a second look: one rule (the stop) changed after the first, blind run, which gave +4.06% a year for the formula and +0.42% for Claude. The NIFTY 50 index stands in for the ETF, and the Wikipedia factor is off because its data starts in 2015.",
};
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function renderBacktest(report, onPickDay) {
  const { period, stats } = report;
  byId("period-note").textContent = `Decided by ${report.trader === "claude" ? "Claude" : "the fixed formula"}. ${PERIOD_NOTES[period.key]} ${day(period.start)} to ${day(period.end)}.`;
  byId("backtest-verdict").textContent = verdictText(report.comparison);
  renderTiles(stats, report.sharpe_interval);
  renderEquityChart(report, onPickDay);
  renderComparison(report.comparison);
  byId("target-line").replaceChildren(
    el("span", { class: "target-dot" }),
    ` ${stats.months_hit_target} of ${stats.months} months hit the ${signedPercent(report.config.monthly_target, 0)} target. `
    + `${stats.months_positive} of ${stats.months} made money.`);
  renderHeatmap(report.monthly, report.yearly);
  renderYears(report.yearly);
}

/**
 * The fair question is not only "did it beat the ETF?" but "did the timing add anything
 * over holding a smaller, constant amount of the ETF?".
 */
function verdictText([system, buyAndHold, sameExposure]) {
  const gap = system.cagr - buyAndHold.cagr;
  const addedReturn = system.cagr > sameExposure.cagr;
  const softerFall = system.max_drawdown < sameExposure.max_drawdown;
  const timing = {
    "true,true": "So the timing improved both return and risk.",
    "true,false": "So the timing added return, but not safety.",
    "false,true": "So the timing did not add return, but it did soften the worst fall.",
    "false,false": "So in this period the timing improved neither return nor risk.",
  }[[addedReturn, softerFall]];
  return `The system made ${percent(system.cagr)} a year, ${number(Math.abs(gap) * 100, 1)} points ${gap < 0 ? "less" : "more"} than buy and hold, `
    + `with a worst fall of ${percent(system.max_drawdown)} instead of ${percent(buyAndHold.max_drawdown)}. `
    + `Keeping a constant ${percent(system.exposure, 0)} in the ETF would have made ${percent(sameExposure.cagr)} a year `
    + `with a worst fall of ${percent(sameExposure.max_drawdown)}. ${timing}`;
}

function renderTiles(stats, [low, high]) {
  const tiles = [
    ["Return per year", percent(stats.cagr, 2), "Average yearly growth, compounded (CAGR)"],
    ["Worst fall", percent(stats.max_drawdown, 2), "Biggest drop from an earlier peak (max drawdown)"],
    ["Sharpe ratio", number(stats.sharpe), `Return per unit of ups and downs. 90% likely range: ${number(low)} to ${number(high)}`],
    ["Trades won", percent(stats.win_rate, 0), `Average win ${signedPercent(stats.avg_win_pct)}, average loss ${signedPercent(stats.avg_loss_pct)} of the account`],
    ["Trades", number(stats.trades, 0), `Held ${number(stats.avg_days_held, 0)} trading days on average`],
    ["Profit factor", number(stats.profit_factor), "Coins won for every coin lost. Above 1 is a profit"],
    ["Money at work", percent(stats.exposure, 0), "Average share of the account invested (exposure)"],
    ["Costs paid", coins(stats.total_costs), "Fees and slippage, already taken off every result"],
  ];
  byId("stat-tiles").replaceChildren(...tiles.map(([label, value, hint]) =>
    el("div", { class: "stat-tile" }, el("h3", {}, label), el("strong", {}, value), el("p", {}, hint))));
}

function renderEquityChart({ curve, config, stats }, onPickDay) {
  const column = (key) => curve.map((point) => point[key]);
  const benchmark = column("benchmark");
  lineChart(byId("equity-chart"), {
    label: `Account value over time: the system ends at ${coins(curve.at(-1).equity)}, buy and hold at ${coins(benchmark.at(-1))}. `
      + `The system's worst fall was ${percent(stats.max_drawdown)}. Use the arrow keys to read each day.`,
    dates: column("date"),
    onPick: onPickDay,
    panels: [
      {
        title: "Account value",
        height: 270,
        axisFormat: millions,
        valueFormat: coins,
        series: [
          { name: "Buy and hold", style: "series-benchmark", values: benchmark },
          { name: "FiveFactor", style: "series-system", values: column("equity") },
        ],
      },
      {
        title: "Below peak",
        height: 130,
        axisFormat: (value) => percent(value, 0),
        valueFormat: (value) => percent(value),
        limit: { value: -config.drawdown_breaker, label: `Breaker at ${percent(-config.drawdown_breaker, 0)}` },
        series: [
          { name: "Buy and hold", style: "series-benchmark", values: fallsFromPeak(benchmark, config.starting_coins) },
          { name: "FiveFactor", style: "series-system", values: column("drawdown").map((fall) => -fall), area: true },
        ],
      },
    ],
  });
}

/** Each day's distance below the highest value so far, as a negative fraction. */
function fallsFromPeak(values, startValue) {
  let peak = startValue;
  return values.map((value) => {
    peak = Math.max(peak, value);
    return value / peak - 1;
  });
}

function renderComparison(rows) {
  const names = [rows[0].name, "Buy and hold", `Hold a constant ${percent(rows[2].exposure, 0)} invested`];
  byId("comparison-table").replaceChildren(table(
    "The system against other ways of running the same account",
    ["Approach", "Return per year", "Total return", "Worst fall", "Sharpe ratio", "Money at work", "Trades"],
    rows.map((row, i) => [
      names[i] ?? `${row.name} (${row.note})`, percent(row.cagr, 2), signedPercent(row.total_return), percent(row.max_drawdown, 2),
      number(row.sharpe), percent(row.exposure, 0), number(row.trades, 0),
    ])));
}

function renderHeatmap(monthly, yearly) {
  const byMonth = new Map(monthly.map((month) => [month.month, month]));
  const rows = yearly.map(({ year, ret }) => {
    const cells = MONTHS.map((_, i) => heatCell(byMonth.get(`${year}-${String(i + 1).padStart(2, "0")}`)));
    const row = tableRow([String(year)]);
    row.append(...cells, el("td", { class: "year-total" }, signedPercent(ret)));
    return row;
  });
  const heatmap = table("Return for each month, in percent", ["Year", ...MONTHS, "Year total"], []);
  heatmap.className = "heatmap";
  heatmap.tBodies[0].append(...rows);
  byId("month-heatmap").replaceChildren(heatmap);
}

function heatCell(month) {
  if (!month) return el("td", { class: "no-data" });
  const strength = [0.005, 0.015, 0.03].filter((step) => Math.abs(month.ret) >= step).length; // 0 to 3
  const side = month.ret < 0 ? "loss" : "gain";
  const cell = el("td", { class: `heat-${side}-${strength}` }, signedPercent(month.ret).replace("%", ""));
  if (month.hit_target) {
    cell.append(el("span", { class: "target-dot" }), el("span", { class: "visually-hidden" }, " hit target"));
  }
  return cell;
}

function renderYears(yearly) {
  const limit = Math.max(...yearly.flatMap((year) => [Math.abs(year.ret), Math.abs(year.benchmark)]));
  const bar = (style, value) => el("div", { class: "year-bar" },
    divergingBar(value, limit, style), el("span", {}, signedPercent(value)));
  byId("year-bars").replaceChildren(
    el("ul", { class: "legend" },
      el("li", {}, el("span", { class: "bar-key series-system" }), "FiveFactor"),
      el("li", {}, el("span", { class: "bar-key series-benchmark" }), "Buy and hold")),
    ...yearly.map((year) => el("div", { class: "year-row" },
      el("strong", {}, String(year.year)),
      el("div", {}, bar("series-system", year.ret), bar("series-benchmark", year.benchmark)))));
}
