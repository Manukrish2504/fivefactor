// Today: the latest decision in one word, where the money goes, what Claude says, and the five factors.

import { getJson } from "./api.js";
import { bar, chip, el, svg } from "./dom.js";
import { FACTORS, FACTOR_NAMES, day, judge, number, percent, signed, why } from "./format.js";

const WORDS = { BUY: "Buy", SELL: "Sell", HOLD: "Hold", "STAY OUT": "Stay out" };
const BLUE = "#0049ff", AMBER = "#ffc45a";

let openFactor = "attention"; // which factor row is expanded
let ownKey = ""; // a visitor's own Anthropic key: kept in memory only, gone on reload
let live = null; // Claude's answer when asked from this page: null, "busy", an answer, or { error }

export function todayScreen(view) {
  return [decision(view), factorCard(view)];
}

function decision(view) {
  const today = view.todays[view.trader];
  const held = Math.round(today.held * 100), want = Math.round(today.target * 100);
  const word = WORDS[today.action];
  const plan = today.action === "HOLD" ? `Keep the ${held}% already invested. Nothing to do.`
    : today.action === "STAY OUT" ? "Own nothing and wait."
    : `Go from ${held}% to ${want}% invested at the next open.`;
  return el("section", { class: "decision", "aria-label": "Latest decision" },
    el("div", { class: "call" },
      el("p", { class: "soft", style: "font-size:15px" }, `NIFTYBEES at the close, ${day(today.date)}`),
      el("h1", { class: `word ${word.length > 4 ? "long" : word.length > 3 ? "wide" : ""}` }, word),
      el("p", { class: "plan" }, plan),
      el("p", { class: "why" }, (view.trader === "claude" ? "Claude: " : "") + why(today.reason))),
    cluster(held, want),
    claudeCard(view),
    honest(view));
}

/** 100 dots, one per rupee in every hundred: invested, about to move, or cash. */
function cluster(held, want) {
  const low = Math.min(held, want), high = Math.max(held, want), verb = want < held ? "sell" : "buy";
  const dots = Array.from({ length: 100 }, (_, k) => {
    const radius = 9.7 * Math.sqrt(k + 0.5), angle = k * 2.39996; // sunflower spiral: even spacing
    const [fill, stroke, r] = k < low ? [BLUE, BLUE, 6.9] : k < high ? [AMBER, "#e79a1c", 6.9] : ["rgb(255 255 255 / 0.65)", "#8fa0c0", 5.6];
    return svg("circle", { cx: (radius * Math.cos(angle)).toFixed(1), cy: (radius * Math.sin(angle)).toFixed(1), r, fill, stroke, "stroke-width": 1.5 });
  });
  const key = (style, count, text) => el("li", {}, el("span", { class: "dot", style }), el("b", {}, String(count)), el("span", {}, text));
  return el("figure", { class: "disc" },
    svg("svg", { class: "cluster", viewBox: "-104 -104 208 208", role: "img", "aria-label": `Of every 100 rupees: ${low} invested, ${high - low} to ${verb}, ${100 - high} in cash` }, ...dots),
    el("figcaption", {}, el("ul", { class: "key" },
      key(`background:${BLUE}`, low, "already invested"),
      high > low && key(`background:${AMBER}`, high - low, `to ${verb}`),
      key("border:1.5px solid #8fa0c0;box-sizing:border-box", 100 - high, "stay in cash"))));
}

/** Claude's own decision for the same day: the saved one the backtest uses, or one asked for right now. */
function claudeCard(view) {
  const saved = view.todays.claude, formula = view.todays.rules;
  const asked = live && live !== "busy" && !live.error ? live : null;
  const answer = asked ?? (view.trader === "claude" ? { ...saved.call, state: saved.sent, target: saved.target, action: saved.action } : null);

  const button = el("button", { type: "button", class: answer ? "go" : "cta", disabled: live === "busy", "aria-busy": String(live === "busy"), onclick: () => askClaude(view) },
    live === "busy" && svg("svg", { class: "spin", width: 18, height: 18, viewBox: "0 0 18 18", fill: "none", stroke: "currentColor", "stroke-width": 2.2, "stroke-linecap": "round", "aria-hidden": "true" }, svg("path", { d: "M9 2a7 7 0 1 1-7 7" })),
    live === "busy" ? "Claude is reading" : answer ? "Ask Claude again, live" : "Ask Claude to decide");

  // On a hosted copy the server has no Claude of its own, so each visitor brings their own key.
  const needsKey = !view.meta.claude_ready;
  button.disabled ||= needsKey && !ownKey;
  const field = el("label", { class: "own-key" }, "Your Anthropic API key",
    el("input", { type: "password", autocomplete: "off", spellcheck: "false", placeholder: "sk-ant-…", value: ownKey,
      oninput: (event) => { ownKey = event.target.value.trim(); button.disabled = live === "busy" || (needsKey && !ownKey); } }),
    el("small", {}, "Used for this one question on your own account, then forgotten. It is never stored or logged. ",
      el("a", { href: "https://platform.claude.com/", target: "_blank", rel: "noopener" }, "Get a key")));
  const keyEntry = needsKey ? field : el("details", { class: "own-key-more" }, el("summary", {}, "Use my own Claude key instead"), field);

  if (!answer) {
    return el("div", { class: "ask" }, el("div", { class: "ask-in" },
      el("div", {}, el("h2", {}, "Would Claude agree?"),
        el("p", { class: "soft" }, "Claude reads the same five scores and picks the size. It never sees the date, price or name, so it cannot lean on memory."),
        live?.error && el("p", { class: "soft lose", role: "alert" }, live.error)),
      button), keyEntry);
  }

  const cap = (view.todays.claude ?? formula).size_cap, held = (view.todays.claude ?? formula).held;
  const step = (name, value) => el("div", {}, el("dt", {}, name), el("dd", {}, value));
  const band = percent(view.meta.config.rebalance_band, 0).replace("%", " points");
  const wanted = Math.min(answer.exposure_pct / 100, cap);
  const after = answer.action === "HOLD" && Math.abs(wanted - held) > 0.005
    ? `The gap between ${percent(wanted, 0)} and ${percent(held, 0)} is under ${band}, so it holds rather than pay to trade.`
    : `Its order: ${WORDS[answer.action].toLowerCase()}, leaving ${percent(answer.target, 0)} invested.`;
  const compare = asked
    ? ` The formula's order today: ${WORDS[formula.action].toLowerCase()}, leaving ${percent(formula.target, 0)} invested.`
      + (asked.saved_exposure_pct == null ? "" : ` Claude's saved answer for this day, the one the backtest replays, was ${asked.saved_exposure_pct}%.`)
    : " This is the saved answer the backtest replays.";
  return el("div", { class: "ask", role: "status" },
    el("div", { class: "ask-in" }, el("h2", {}, asked ? "Claude, asked just now" : "How Claude got there"), button),
    el("dl", { class: "steps" },
      step("Claude wanted", `${answer.exposure_pct}%`),
      step("Risk rule allows", percent(cap, 0)),
      step("Already invested", percent(held, 0)),
      step("How clear-cut", `${answer.conviction} of 5`)),
    asked && el("blockquote", {}, asked.reason, el("small", { style: "display:block" }, `Main risk it named: ${asked.main_risk}`)),
    el("p", { class: "soft" }, after + compare),
    live?.error && el("p", { class: "soft lose", role: "alert" }, live.error),
    el("details", {}, el("summary", {}, "See exactly what Claude was sent"), el("pre", {}, compactJson(answer.state))),
    keyEntry);
}

async function askClaude(view) {
  live = "busy";
  view.redraw();
  try {
    live = await getJson("/api/agent/live", ownKey ? { "X-Claude-Key": ownKey } : undefined);
  } catch (error) {
    live = { error: error.message };
  }
  view.redraw();
}

/** Pretty JSON, but with each {now, week_ago, month_ago} triple kept on one line. */
const compactJson = (value) => JSON.stringify(value, null, 1)
  .replace(/\{\s+("now"[^}]*?)\s+\}/g, (_, inner) => `{ ${inner.replace(/\s+/g, " ")} }`);

function honest(view) {
  const [system, hold] = view.reports[view.trader].holdout.comparison;
  const verdict = system.cagr > hold.cagr ? "It beat just holding the index"
    : system.cagr > 0 ? "It made money, but less than just holding the index" : "It lost money while the index gained";
  return el("div", { class: "honest" },
    el("p", {}, el("strong", { style: "font-weight:650" }, "Does it work? "),
      `${verdict}: ${percent(system.cagr)} a year against ${percent(hold.cagr)}, on 2009 to 2015 prices.`),
    el("button", { type: "button", class: "go", onclick: () => view.set({ screen: "backtest" }) }, "See the backtest"));
}

function factorCard(view) {
  const today = view.todays[view.trader], inputs = today.inputs;
  const gap = inputs.close / inputs.sma200 - 1, dip = today.scores.pullback;
  const reading = {
    trend: `Price is ${percent(Math.abs(gap))} ${gap < 0 ? "below" : "above"} its 200-day average`,
    pullback: dip > 0.15 ? "Price dipped over the last few days" : dip < -0.15 ? "Price ran up over the last few days" : "No sharp move in the last few days",
    calm: `India VIX is ${number(inputs.india_vix)}`,
    macro: `Dollar at ₹${number(inputs.usdinr)}, Brent at $${number(inputs.brent)}`,
    attention: `Crash articles read at ${number(inputs.crash_reading_vs_normal)}× normal`,
  };
  const verdict = (period, key) => {
    const test = view.reports.rules[period].what_ifs.find((row) => row.name === `without ${key}`);
    const label = period === "dev" ? "Design period: " : "Final test: ";
    if (test.note) return chip(`${label}no data before 2015`, "chip flat");
    const { word, style } = judge(test.sharpe_change);
    return chip(label + word.toLowerCase(), style);
  };
  const row = (key) => {
    const info = view.meta.factors[key], open = openFactor === key;
    return el("div", {},
      el("button", { type: "button", class: "f-row", "aria-expanded": String(open), onclick: () => { openFactor = open ? null : key; view.redraw(); } },
        el("span", {}, el("strong", {}, FACTOR_NAMES[key]), el("small", {}, reading[key])),
        bar(today.scores[key]),
        el("span", { class: "num" }, signed(today.scores[key])),
        svg("svg", { width: 16, height: 16, viewBox: "0 0 16 16", fill: "none", stroke: "#4a5565", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" }, svg("path", { d: "M4 6l4 4 4-4" }))),
      open && el("div", { class: "f-more" },
        el("p", {}, el("strong", { style: "font-weight:650" }, `${info.question} `), info.why),
        el("p", { class: "soft" }, `Reads ${info.input.replace(/^Pageviews/, "pageviews")}. Source: ${info.source}.`),
        el("div", { class: "verdicts" }, verdict("dev", key), verdict("holdout", key))));
  };
  const { out_score: out, full_score: full } = view.meta.config;
  const at = (score) => `${(score + 1) * 50}%`;
  return el("section", { class: "card factors", "aria-label": "The five factors" },
    el("div", { class: "tools", style: "margin-bottom:4px" }, el("h2", {}, "Five factors, equal votes"), el("small", {}, "Pick one to see why it is here")),
    el("div", { class: "ends", "aria-hidden": "true" }, el("span"), el("span", {}, el("span", {}, "Stay away"), el("span", {}, "Own it")), el("span"), el("span")),
    ...FACTORS.map(row),
    el("div", { class: "total" },
      el("div", { style: "display:flex;justify-content:space-between;align-items:baseline;gap:16px" },
        el("h2", {}, "Average score"), el("span", { style: "font-size:26px;font-weight:700;letter-spacing:-0.035em" }, signed(today.score))),
      el("div", { class: "scale", role: "img", "aria-label": `Average score ${signed(today.score)} on a scale from −1 to +1` },
        el("div", { class: "run" }), el("div", { class: "now", style: `left:${at(today.score)}` }),
        el("span", { style: "left:0" }, "−1"),
        el("span", { style: `left:${at(out)};transform:translateX(-50%)` }, `Own nothing below ${signed(out)}`),
        el("span", { style: `left:${at(full)};margin-left:40px` }, `Own in full above ${signed(full)}`),
        el("span", { style: "right:0" }, "+1"))));
}
