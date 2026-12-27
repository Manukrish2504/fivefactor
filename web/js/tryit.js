// Try it: switch factors off or move a rule, and the server runs the whole design-period backtest again.

import { postJson } from "./api.js";
import { lineChart } from "./chart.js";
import { el } from "./dom.js";
import { FACTORS, FACTOR_NAMES, day, millions, number, percent, signed } from "./format.js";

// Each slider steps through a short list of values; the frozen rules sit on one of the steps.
const SLIDERS = [
  { key: "smooth_days", label: "Average the score over", steps: [1, 5, 10, 20, 30], show: (v) => (v === 1 ? "1 day" : `${v} days`) },
  { key: "risk_per_trade", label: "Risk on one trade", steps: [0.01, 0.02, 0.03, 0.05], show: (v) => `${percent(v, 0)} of the account` },
  { key: "cost_per_side", label: "Cost per buy or sell", steps: [0, 0.00075, 0.0015], show: (v) => (v ? percent(v, 3) : "Free") },
];

let changes = {}; // settings that differ from the frozen rules, e.g. { w_trend: 0, smooth_days: 20 }
let result = null; // the report for `changes`; null while it equals the frozen rules
let busy = false;
let latest = 0; // only the newest answer from the server is shown

export function tryScreen(view) {
  const frozen = view.meta.config, base = view.reports.rules.dev, mine = result ?? base;
  const isFrozen = !Object.keys(changes).length;
  const value = (key) => changes[key] ?? frozen[key];

  async function change(key, next) {
    if (next === frozen[key]) delete changes[key]; else changes[key] = next;
    const turn = ++latest;
    busy = Object.keys(changes).length > 0;
    if (!busy) result = null;
    view.redraw();
    if (!busy) return;
    try {
      const report = await postJson("/api/simulate", { overrides: changes });
      if (turn === latest) result = report;
    } catch (error) {
      if (turn === latest) result = { ...base, error: error.message };
    }
    if (turn === latest) { busy = false; view.redraw(); }
  }

  const on = FACTORS.filter((key) => value(`w_${key}`) > 0);
  const switches = FACTORS.map((key) => {
    const isOn = on.includes(key);
    return el("li", {}, el("label", {}, FACTOR_NAMES[key],
      // The last factor left cannot be switched off: the system needs at least one vote.
      el("input", { type: "checkbox", role: "switch", class: "switch", checked: isOn, disabled: isOn && on.length === 1,
        onchange: () => change(`w_${key}`, isOn ? 0 : frozen[`w_${key}`]) })));
  });
  const sliders = SLIDERS.map(({ key, label, steps, show }) => el("div", { class: "rule" },
    el("b", {}, show(value(key))),
    el("label", {}, label, el("input", { type: "range", min: 0, max: steps.length - 1, step: 1, value: steps.indexOf(value(key)), "aria-valuetext": show(value(key)),
      onchange: (event) => change(key, steps[Number(event.target.value)]) }))));

  const gap = (mine.stats.cagr - base.stats.cagr) * 100;
  const title = mine.error ? mine.error
    : isFrozen ? "Change a rule. See what it would have done."
    : busy ? "Running the backtest again…"
    : Math.abs(gap) < 0.05 ? "Your version made the same as the frozen rules."
    : `Your version made ${number(Math.abs(gap), 1)} points a year ${gap > 0 ? "more" : "less"} than the frozen rules.`;

  const readout = ["day", "you", "base", "bench"].map(() => el("strong"));
  readout[0].style.minWidth = "104px";
  const curve = mine.curve;
  const tile = (name, text, delta) => el("div", {}, el("small", {}, name), el("b", {}, text), el("small", {}, isFrozen || busy ? "\u00a0" : delta));
  const points = (now, was, places = 1) => `${signed((now - was) * 100, places)} points`;
  const { stats } = mine, was = base.stats;

  return [
    el("div", { class: "head" },
      el("div", {}, el("h1", { "aria-live": "polite" }, title),
        el("p", {}, "Change a rule and the whole backtest runs again. Design period only: tuning on the final test would stop it being a fair test.")),
      el("button", { type: "button", class: "go", disabled: isFrozen, onclick: () => { changes = {}; result = null; busy = false; latest++; view.redraw(); } }, "Back to the frozen rules")),
    el("div", { class: "try" },
      el("section", { class: "card", "aria-label": "Rules to change" },
        el("h2", {}, "Factors that vote"), el("ul", { class: "switches" }, ...switches),
        el("h2", { style: "margin-bottom:10px" }, "Rules"), ...sliders),
      el("section", { class: `card ${busy ? "busy" : ""}`, "aria-label": "Your result", "aria-busy": String(busy), style: "display:flex;flex-direction:column" },
        el("div", { class: "legend" }, readout[0],
          el("span", {}, el("i"), "Your version ", readout[1]),
          el("span", {}, el("i", { style: "background:#8fa0c0" }), "Frozen rules ", readout[2]),
          el("span", {}, el("i", { class: "b" }), "Hold the index ", readout[3])),
        lineChart({
          series: [{ values: curve.map((p) => p.benchmark), color: "#d67a00" }, { values: base.curve.map((p) => p.equity), color: "#8fa0c0" }, { values: curve.map((p) => p.equity), color: "#0049ff", wide: true }],
          dates: curve.map((p) => p.date),
          format: (v) => (v ? `${number(v / 1e6, 1)}M` : "0"),
          label: "Day to read",
          onRead(i) {
            const texts = [day(curve[i].date), millions(curve[i].equity), millions(base.curve[i].equity), millions(curve[i].benchmark)];
            readout.forEach((node, n) => { node.textContent = texts[n]; });
            return `${texts[0]}: your version ${texts[1]}, frozen rules ${texts[2]}`;
          },
        }),
        el("div", { class: "six" },
          tile("Return per year", percent(stats.cagr), points(stats.cagr, was.cagr)),
          tile("Worst fall", percent(stats.max_drawdown), points(stats.max_drawdown, was.max_drawdown)),
          tile("Sharpe", number(stats.sharpe), signed(stats.sharpe - was.sharpe)),
          tile("Trades won", percent(stats.win_rate, 0), points(stats.win_rate, was.win_rate, 0)),
          tile("Trades", String(stats.trades), signed(stats.trades - was.trades, 0)),
          tile("Money at work", percent(stats.exposure, 0), points(stats.exposure, was.exposure, 0))))),
  ];
}
