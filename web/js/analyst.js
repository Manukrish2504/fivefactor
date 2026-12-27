// "Ask Claude now": one live call for the latest day, showing exactly what Claude is sent
// and what it answers. Runs only when asked. The backtest uses saved answers, not this.

import { getJson } from "./api.js";
import { byId, el } from "./dom.js";
import { percent } from "./format.js";

export function setupAnalyst(hasSavedAnswers) {
  byId("analyst").replaceChildren(
    el("header", {},
      el("h3", {}, "Ask Claude now"),
      el("span", { class: "amber-pill" }, "Live")),
    el("p", { class: "note" },
      "Send the latest day to Claude and watch it decide. You will see the exact numbers it receives: factor scores "
      + "only, with no date, price or ticker. "
      + (hasSavedAnswers
        ? "The backtest replays answers saved earlier, so it runs without Claude and never changes."
        : "Claude has not been asked about the past yet, so only the fixed formula has a backtest.")),
    el("button", { type: "button", class: "primary", onclick: ask }, "Ask Claude to decide"),
    el("div", { id: "analyst-answer", "aria-live": "polite" }));
}

async function ask(event) {
  const button = event.currentTarget;
  const answer = byId("analyst-answer");
  button.disabled = true;
  answer.replaceChildren(el("p", { class: "note" }, "Claude is reading the scores… this takes about ten seconds."));
  try {
    answer.replaceChildren(...show(await getJson("/api/agent/live")));
    button.remove();
  } catch (error) {
    answer.replaceChildren(el("p", { class: "note" }, `No answer: ${error.message}`));
    button.disabled = false;
  }
}

function show(call) {
  const saved = call.saved_exposure_pct;
  return [
    el("p", { class: "analyst-own" },
      el("span", {}, "Claude's decision, live"),
      el("strong", {}, `${call.action} · wants ${percent(call.target, 0)} invested`),
      el("span", {}, (call.target < call.exposure_pct / 100 ? `Claude asked for ${call.exposure_pct}%; the risk rule cut it down. ` : "")
        + (saved == null ? "" : `Its saved answer for this day was ${saved}%: `
          + (saved === call.exposure_pct ? "the same." : "different. Claude does not always repeat itself, which is why the backtest uses saved answers.")))),
    el("p", { class: "analyst-briefing" }, call.reason),
    el("div", { class: "analyst-facts" },
      fact("How clear-cut is it?", `${call.conviction} of 5`),
      fact("Biggest risk in the scores", call.main_risk)),
    el("details", {},
      el("summary", {}, "Exactly what Claude was sent"),
      el("pre", {}, JSON.stringify(call.state, null, 1))),
  ];
}

function fact(question, value) {
  return el("div", { class: "factor-verdict neutral" }, el("small", {}, question), el("strong", {}, value));
}
