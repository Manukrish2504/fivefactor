// The latest decision, the honest summary of whether it works, and the factor cards.

import { byId, divergingBar, el, FACTOR_NAMES } from "./dom.js";
import { day, judgeRemoval, number, percent, signed } from "./format.js";

const ACTION_MEANING = {
  BUY: "Buy at the next open.",
  SELL: "Sell everything at the next open.",
  HOLD: "Keep the position we already have.",
  "STAY OUT": "Own nothing and wait.",
};

export function renderHero(meta, today) {
  const { buy_threshold: buy, sell_threshold: sell } = meta.config;
  byId("hero").replaceChildren(
    el("div", { class: "hero-decision" },
      el("h1", {},
        el("span", { class: "hero-date" }, `NIFTYBEES at the close on ${day(today.date)}`),
        el("span", { class: "hero-action" }, today.action)),
      el("p", { class: "hero-meaning" }, ACTION_MEANING[today.action]),
      el("p", { class: "hero-reason" }, today.reason),
      el("p", { class: "hero-paper" }, "Paper money only: Dumroo Coins (DC).")),
    el("div", { class: "hero-scores" },
      el("div", { class: "score-row score-axis", "aria-hidden": "true" },
        el("span"),
        el("span", { class: "axis-ends" }, el("span", {}, "−1 stay away"), el("span", {}, "0"), el("span", {}, "own it +1"))),
      ...Object.keys(today.scores).map((factor) => scoreRow(factor, today)),
      compositeRow(today.score, buy, sell)),
  );
}

function scoreRow(factor, today) {
  return el("div", { class: "score-row" },
    el("div", {}, el("strong", {}, FACTOR_NAMES[factor]), el("small", {}, inputText(factor, today.inputs))),
    divergingBar(today.scores[factor], 1, "grow"),
    el("span", { class: "score-value" }, signed(today.scores[factor])));
}

/** The raw market reading behind each score. */
function inputText(factor, inputs) {
  const distance = inputs.close / inputs.sma200 - 1;
  return {
    trend: `Price ${number(inputs.close)}, ${percent(Math.abs(distance))} ${distance < 0 ? "below" : "above"} its 200-day average of ${number(inputs.sma200)}`,
    pullback: "How sharply price moved over the last 2 days",
    calm: `India VIX (expected market swings) at ${number(inputs.india_vix)}`,
    macro: `1 US dollar = ${number(inputs.usdinr)} rupees, Brent crude $${number(inputs.brent)}`,
    attention: `Crash articles read at ${number(inputs.crash_reading_vs_normal)}× the normal rate`,
  }[factor];
}

/** The average of the five, on the same axis, with the buy and sell lines marked. */
function compositeRow(score, buy, sell) {
  const position = (value) => `left:${(value + 1) * 50}%`;
  const bar = divergingBar(score, 1, "grow composite");
  bar.append(
    el("span", { class: "threshold sell", style: position(sell) }, `Sell ${signed(sell)}`),
    el("span", { class: "threshold buy", style: position(buy) }, `Buy ${signed(buy)}`));
  return el("div", { class: "score-row score-total" },
    el("div", {}, el("strong", {}, "Composite score"),
      el("small", {}, `Average of the five. Buy at ${signed(buy)} or higher; once holding, sell at ${signed(sell)} or lower.`)),
    bar,
    el("span", { class: "score-value" }, signed(score)));
}

export function renderHonestResult(holdout) {
  const [system, buyAndHold, sameExposure] = holdout.comparison;
  byId("honest-result").replaceChildren(
    el("strong", {}, "Does it work? "),
    `On data held back from the design (2023 to 2026) the system made ${percent(system.cagr)} a year with a worst fall of `
    + `${percent(system.max_drawdown)}. Simply holding the ETF made ${percent(buyAndHold.cagr)} a year with a worst fall of `
    + `${percent(buyAndHold.max_drawdown)}. Keeping a constant ${percent(system.exposure, 0)} in the ETF, with no decisions at all, made `
    + `${percent(sameExposure.cagr)} with ${percent(sameExposure.max_drawdown)}. `,
    el("a", { href: "#backtest" }, "See the backtest"));

  const [low, high] = holdout.sharpe_interval;
  byId("skill-limit").textContent = `The holdout's likely Sharpe range, ${number(low)} to ${number(high)}, `
    + (low <= 0 ? "includes zero, so the result could be luck." : "is above zero, but it is still one short period.");
}

export function renderFactors(meta, today, reports) {
  byId("factor-cards").replaceChildren(
    ...Object.entries(meta.factors).map(([factor, info]) => factorCard(factor, info, today, reports)));
  byId("factor-overlap").textContent =
    `Are they five different opinions? Mostly. ${closestPair(reports.dev, "development")} `
    + `${closestPair(reports.holdout, "the holdout")} (1 would mean identical, 0 unrelated.)`;
}

function factorCard(factor, info, today, reports) {
  const isOurs = factor === "attention";
  return el("article", { class: `factor-card ${isOurs ? "ours" : ""}` },
    el("header", {},
      el("h3", {}, FACTOR_NAMES[factor]),
      isOurs ? el("span", { class: "amber-pill" }, "Our own invention") : "",
      el("span", { class: "factor-score" }, el("small", {}, "Now "), signed(today.scores[factor]))),
    el("p", { class: "factor-question" }, info.question),
    el("dl", {},
      el("dt", {}, "Looks at"), el("dd", {}, info.input),
      el("dt", {}, "Why it should work"), el("dd", {}, info.why),
      el("dt", {}, "Source"), el("dd", {}, info.source)),
    el("div", { class: "factor-verdicts" },
      verdict("Development", factor, reports.dev),
      verdict("Holdout", factor, reports.holdout)));
}

function verdict(periodName, factor, report) {
  const row = report.what_ifs.find((r) => r.group === "Leave one factor out" && r.name === `without ${factor}`);
  const change = row.sharpe_change;
  const { style, word } = judgeRemoval(change);
  return el("div", { class: `factor-verdict ${style}` },
    el("small", {}, periodName),
    el("strong", {}, word),
    el("small", {}, `Sharpe ${signed(change)} without it`));
}

/** The two factors whose scores move together most, in words. */
function closestPair(report, periodName) {
  const names = Object.keys(report.factor_correlation);
  const pairs = names.flatMap((a, i) => names.slice(i + 1).map((b) => ({ a, b, value: report.factor_correlation[a][b] })));
  const top = pairs.reduce((best, pair) => (Math.abs(pair.value) > Math.abs(best.value) ? pair : best));
  return `In ${periodName} the most related pair was ${FACTOR_NAMES[top.a].toLowerCase()} and `
    + `${FACTOR_NAMES[top.b].toLowerCase()}, with a correlation of ${number(top.value)}.`;
}
