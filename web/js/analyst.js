// "AI analyst": Claude reviews the decision the rules made, answers a fixed set of typed
// questions, and makes its own decision inside the same risk limits. Runs only when asked.

import { getJson } from "./api.js";
import { byId, el, FACTOR_NAMES } from "./dom.js";
import { percent } from "./format.js";

const STANCE_STYLE = { agree: "helped", "agree with caution": "neutral", disagree: "hurt" };

export function setupAnalyst() {
  byId("analyst").replaceChildren(
    el("header", {},
      el("h3", {}, "AI analyst"),
      el("span", { class: "amber-pill" }, "Claude")),
    el("p", { class: "note" },
      "Claude reads the same numbers as the rules, reviews their decision, and makes its own. Its decision is held to "
      + "the same risk limits. It is not in any backtest figure on this page: a language model has read about every "
      + "market move in our data, so testing it on the past would be cheating. It has no track record."),
    el("button", { type: "button", class: "primary", onclick: ask }, "Ask Claude to decide"),
    el("div", { id: "analyst-answer", "aria-live": "polite" }));
}

async function ask(event) {
  const button = event.currentTarget;
  const answer = byId("analyst-answer");
  button.disabled = true;
  answer.replaceChildren(el("p", { class: "note" }, "Claude is reading the state… this takes about ten seconds."));
  try {
    answer.replaceChildren(...show(await getJson("/api/analyst")));
    button.remove();
  } catch (error) {
    answer.replaceChildren(el("p", { class: "note" }, `No review: ${error.message}`));
    button.disabled = false;
  }
}

function show(review) {
  const conflicts = review.factors_in_conflict.map((factor) => FACTOR_NAMES[factor]).join(", ") || "None";
  const same = review.own.action === review.rules_decision.action;
  return [
    el("p", { class: "analyst-own" },
      el("span", {}, "Claude's own decision"),
      el("strong", {}, `${review.own.action} · hold ${percent(review.own.target, 0)}`),
      el("span", {}, `The rules say ${review.rules_decision.action} · hold ${percent(review.rules_decision.target, 0)}. `
        + (same ? "They agree on the order." : "They disagree.")
        + (review.own.capped ? ` Claude asked for ${review.own_exposure_pct}%; the risk rule cut it down.` : ""))),
    el("p", { class: "analyst-briefing" }, review.own_reason),
    el("div", { class: "analyst-facts" },
      fact("Does the rules\u2019 decision follow from the numbers?", review.stance, STANCE_STYLE[review.stance]),
      fact("How clear-cut is it?", `${review.confidence} of 5`),
      fact("Factors pointing the other way", conflicts),
      fact("Biggest risk in the numbers", review.biggest_risk)),
    el("p", { class: "analyst-briefing" }, review.briefing),
    el("p", { class: "note" }, `Answered by ${review.model}. Untested: a view for a person to weigh, not a forecast or advice.`),
  ];
}

function fact(question, value, style = "neutral") {
  return el("div", { class: `factor-verdict ${style}` }, el("small", {}, question), el("strong", {}, value));
}
