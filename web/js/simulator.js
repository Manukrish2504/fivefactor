// "Try it yourself": sliders that re-run the backtest on the design period through /api/simulate.
// To add a setting, add one line to SETTINGS; the key must match a field in fivefactor/config.py.

import { postJson } from "./api.js";
import { byId, el, FACTOR_NAMES, table } from "./dom.js";
import { coins, millions, number, percent, signed, signedPoints } from "./format.js";
import { lineChart } from "./charts.js";

const SETTINGS = [
  { key: "full_score", label: "Full line", hint: "Hold a full position when the score is at or above this.", min: -0.5, max: 0.5, step: 0.05, show: (v) => signed(v) },
  { key: "out_score", label: "Out line", hint: "Hold nothing when the score is at or below this. Must be under the full line.", min: -0.5, max: 0.5, step: 0.05, show: (v) => signed(v) },
  { key: "smooth_days", label: "Smoothing", hint: "Days the score is averaged over. 1 means act on the raw daily score.", min: 1, max: 30, step: 1, show: (v) => `${number(v, 0)} days` },
  { key: "rebalance_band", label: "Rebalance band", hint: "Only trade when the wanted and held position differ by more than this.", min: 0, max: 0.5, step: 0.05, show: (v) => percent(v, 0) },
  { key: "risk_per_trade", label: "Risk per trade", hint: "Share of the account lost if the stop is hit with a full position.", min: 0.0025, max: 0.05, step: 0.0025, show: (v) => percent(v, 2) },
  { key: "stop_atr", label: "Stop distance", hint: "In ATRs: the average daily price range over 14 days.", min: 0.5, max: 6, step: 0.25, show: (v) => `${number(v)} ATR` },
  { key: "monthly_target", label: "Monthly target", hint: "The yardstick: a month at or above this counts as a hit.", min: 0, max: 0.1, step: 0.005, show: (v) => percent(v) },
  { key: "cost_per_side", label: "Cost per side", hint: "Charged on every buy and every sell.", min: 0, max: 0.005, step: 0.00025, show: (v) => percent(v, 3) },
];
const WEIGHTS = Object.keys(FACTOR_NAMES).map((factor) => ({ key: `w_${factor}`, label: FACTOR_NAMES[factor], min: 0, max: 1, step: 0.05 }));

const MEASURES = [
  { label: "Return per year", key: "cagr", show: (v) => percent(v, 2), change: (v) => signedPoints(v, 2) },
  { label: "Worst fall", key: "max_drawdown", show: (v) => percent(v, 2), change: (v) => signedPoints(v, 2) },
  { label: "Sharpe ratio", key: "sharpe", show: (v) => number(v), change: (v) => signed(v) },
  { label: "Trades won", key: "win_rate", show: (v) => percent(v), change: (v) => signedPoints(v) },
  { label: "Trades", key: "trades", show: (v) => number(v, 0), change: (v) => signed(v, 0) },
  { label: "Money at work", key: "exposure", show: (v) => percent(v), change: (v) => signedPoints(v) },
  { label: "Costs paid", key: "total_costs", show: (v) => coins(v), change: (v) => signed(v, 0) },
];

let defaults; // the frozen settings
let frozenReport; // their design-period report

export function setupSimulator(meta, devReport) {
  defaults = meta.config;
  frozenReport = devReport;
  const form = byId("simulator-form");
  form.replaceChildren(
    el("fieldset", {}, el("legend", {}, "How much each factor counts"), ...WEIGHTS.map(sliderRow)),
    el("fieldset", {}, el("legend", {}, "Rules"), ...SETTINGS.map(sliderRow)),
    el("div", { class: "simulator-buttons" },
      el("button", { type: "submit", class: "primary" }, "Run backtest"),
      el("button", { type: "button", onclick: reset }, "Reset")));
  form.addEventListener("input", () => {
    showSliderValues();
    setStatus("Settings changed. Run the backtest to update the results.");
  });
  form.addEventListener("submit", run);
  reset();
}

function sliderRow({ key, label, hint, min, max, step }) {
  return el("div", { class: "slider-row" },
    el("label", { for: key }, label),
    el("output", { for: key, id: `${key}-value` }),
    el("input", { type: "range", id: key, name: key, min, max, step }),
    hint ? el("small", {}, hint) : "");
}

const sliderValue = (key) => Number(byId(key).value);

/** Weights are shown as shares because the engine rescales them to add up to 100%. */
function showSliderValues() {
  const total = WEIGHTS.reduce((sum, { key }) => sum + sliderValue(key), 0);
  for (const { key } of WEIGHTS) byId(`${key}-value`).textContent = percent(total ? sliderValue(key) / total : 0, 0);
  for (const { key, show } of SETTINGS) byId(`${key}-value`).textContent = show(sliderValue(key));
}

function reset() {
  for (const { key } of [...WEIGHTS, ...SETTINGS]) byId(key).value = defaults[key];
  showSliderValues();
  setStatus("These are the frozen settings. Move a slider, then run the backtest.");
  showResult(null);
}

async function run(event) {
  event.preventDefault();
  const button = event.submitter ?? byId("simulator-form").querySelector(".primary");
  const overrides = Object.fromEntries([...WEIGHTS, ...SETTINGS].map(({ key }) => [key, sliderValue(key)]));
  button.disabled = true;
  setStatus("Running the backtest on 2016 to 2022…");
  try {
    showResult(await postJson("/api/simulate", { overrides }));
    setStatus("Done. Your version is compared with the frozen settings below.");
  } catch (error) {
    setStatus(`Could not run: ${plainNames(error.message)}. The results below are from before.`, true);
  } finally {
    button.disabled = false;
  }
}

/** The API names settings by their code names; show the slider labels instead. */
function plainNames(message) {
  return [...WEIGHTS, ...SETTINGS].reduce((text, { key, label }) => text.replaceAll(key, label.toLowerCase()), message)
    .replace(/\.$/, "");
}

function setStatus(text, isError = false) {
  const status = byId("simulator-status");
  status.textContent = text;
  status.classList.toggle("is-error", isError);
}

/** `yours` is the simulated report, or null when nothing has been run yet. */
function showResult(yours) {
  const frozen = frozenReport.stats;
  byId("simulator-table").replaceChildren(table(
    "Your version against the frozen settings",
    ["Measure", "Frozen settings", "Your version", "Difference"],
    MEASURES.map(({ label, key, show, change }) => {
      const mine = yours?.stats[key];
      return [label, show(frozen[key]), mine == null ? "–" : show(mine), mine == null ? "–" : change(mine - frozen[key])];
    })));

  const equity = (report) => report.curve.map((point) => point.equity);
  const series = [{ name: "Frozen settings", style: "series-system", values: equity(frozenReport) }];
  if (yours) series.push({ name: "Your version", style: "series-yours", values: equity(yours) });
  lineChart(byId("simulator-chart"), {
    label: "Account value on the design period for the frozen settings and your version.",
    dates: frozenReport.curve.map((point) => point.date),
    panels: [{ title: "Account value", height: 250, axisFormat: millions, valueFormat: coins, series }],
  });
}
