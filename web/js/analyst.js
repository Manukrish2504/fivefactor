// "AI second opinion": Claude reviews the decision the rules already made and answers
// a fixed set of typed questions. It runs only when asked, and never changes the decision.

import { getJson } from "./api.js";
import { byId, el, FACTOR_NAMES } from "./dom.js";

const STANCE_STYLE = { agree: "helped", "agree with caution": "neutral", disagree: "hurt" };

export function setupAnalyst() {
  byId("analyst").replaceChildren(
    el("header", {},
      el("h3", {}, "AI second opinion"),
      el("span", { class: "amber-pill" }, "Claude")),
    el("p", { class: "note" },
      "The rules above made the decision. Claude reads the same numbers and answers five fixed questions about it. "
      + "It cannot change the decision and is not part of the backtest: a language model has read about every market "
      + "move in our data, so testing it on the past would be cheating."),
    el("button", { type: "button", class: "primary", onclick: ask }, "Ask Claude to review this decision"),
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
  return [
    el("div", { class: "analyst-facts" },
      fact("Does the decision follow from the numbers?", review.stance, STANCE_STYLE[review.stance]),
      fact("How clear-cut is it?", `${review.confidence} of 5`),
      fact("Factors pointing the other way", conflicts),
      fact("Biggest risk in the numbers", review.biggest_risk)),
    el("p", { class: "analyst-briefing" }, review.briefing),
    el("p", { class: "note" }, `Answered by ${review.model}. A second opinion for a person to weigh, not a forecast or advice.`),
  ];
}

function fact(question, value, style = "neutral") {
  return el("div", { class: `factor-verdict ${style}` }, el("small", {}, question), el("strong", {}, value));
}
