// Entry point: loads the data, remembers which period is selected, and asks each
// section module to draw itself. No section talks to another except through here.

import { getJson } from "./js/api.js";
import { byId, el } from "./js/dom.js";
import { renderFactors, renderHero, renderHonestResult } from "./js/today.js";
import { renderBacktest } from "./js/backtest.js";
import { renderWhatIfs } from "./js/whatifs.js";
import { renderRisk } from "./js/risk.js";
import { renderTrades, selectDay } from "./js/trades.js";
import { setupSimulator } from "./js/simulator.js";
import { setupAnalyst } from "./js/analyst.js";

const reports = {}; // { rules: { dev, holdout }, claude: { dev, holdout } }
const todays = {}; // { rules: decision, claude: decision }
let meta;
let period = "holdout";
let trader = "rules";

const TRADER_LABELS = { claude: "Claude", rules: "Fixed formula" };
const TRADER_NOTES = {
  claude: "Claude reads the rulebook and each day's factor scores and picks the position size. It is shown the scores only, "
    + "never the date or the price, so it cannot remember what the market did next. Code enforces every risk limit.",
  rules: "A fixed formula turns the average factor score into a position size. Same factors, same risk limits, no AI.",
};

async function start() {
  drawPeriodToggles();
  highlightCurrentSection();
  try {
    meta = await getJson("/api/meta");
    const traders = Object.keys(meta.traders);
    await Promise.all(traders.map(async (who) => {
      const [today, dev, holdout] = await Promise.all([
        getJson(`/api/today?trader=${who}`),
        getJson(`/api/report/dev?trader=${who}`),
        getJson(`/api/report/holdout?trader=${who}`),
      ]);
      todays[who] = today;
      reports[who] = { dev, holdout };
    }));
    drawTraderToggle(traders);
    setupAnalyst(Boolean(reports.claude));
    renderFactors(meta, todays.rules, reports.rules);
    renderTrader();
    setupSimulator(meta, reports.rules.dev);
  } catch (error) {
    showLoadError(error);
  }
}

/** Redraw everything that depends on who decides: Claude or the fixed formula. */
function renderTrader() {
  byId("trader-note").textContent = TRADER_NOTES[trader];
  renderHero(meta, todays[trader]);
  renderHonestResult(reports[trader].holdout);
  renderPeriod();
}

/** Redraw every section that depends on the Design / Final test choice. */
function renderPeriod() {
  const report = reports[trader][period];
  renderBacktest(report, inspectDay);
  renderWhatIfs(reports.rules[period]); // the what-ifs change the formula's settings
  renderRisk(report);
  renderTrades(report);
}

/** A click on the equity chart jumps to that day's decision. */
function inspectDay(date) {
  selectDay(date);
  byId("day-inspector").scrollIntoView({ block: "center" });
}

function drawPeriodToggles() {
  const choices = [["dev", "Design 2016–26"], ["holdout", "Final test 2009–15"]];
  for (const box of document.querySelectorAll("[data-period-toggle]")) {
    box.setAttribute("role", "group");
    box.setAttribute("aria-label", "Test period");
    box.replaceChildren(...choices.map(([key, label]) =>
      el("button", {
        type: "button",
        "aria-pressed": String(key === period),
        "data-period": key,
        onclick: () => choosePeriod(key),
      }, label)));
  }
}

function drawTraderToggle(traders) {
  const box = document.querySelector("[data-trader-toggle]");
  box.setAttribute("role", "group");
  box.setAttribute("aria-label", "Who decides");
  box.replaceChildren(...traders.map((who) =>
    el("button", {
      type: "button",
      "aria-pressed": String(who === trader),
      "data-trader": who,
      onclick: () => {
        trader = who;
        for (const button of box.children) button.setAttribute("aria-pressed", String(button.dataset.trader === who));
        renderTrader();
      },
    }, TRADER_LABELS[who])));
}

function choosePeriod(key) {
  if (!reports[trader]) return; // still loading
  period = key;
  for (const button of document.querySelectorAll("[data-period]")) {
    button.setAttribute("aria-pressed", String(button.dataset.period === key));
  }
  renderPeriod();
}

function highlightCurrentSection() {
  const links = [...document.querySelectorAll(".section-nav a")];
  const observer = new IntersectionObserver((entries) => {
    const visible = entries.find((entry) => entry.isIntersecting);
    if (!visible) return;
    for (const link of links) {
      const isCurrent = link.hash === `#${visible.target.id}`;
      link.setAttribute("aria-current", String(isCurrent));
      if (isCurrent) link.parentElement.scrollLeft = link.offsetLeft - 24;
    }
  }, { rootMargin: "-30% 0px -65% 0px" });
  document.querySelectorAll("main > section").forEach((section) => observer.observe(section));
}

function showLoadError(error) {
  console.error(error);
  const banner = byId("error-banner");
  banner.hidden = false;
  banner.replaceChildren(
    el("strong", {}, "The page could not load its data. "),
    `${error.message} `,
    el("button", { type: "button", onclick: () => location.reload() }, "Reload"),
  );
  document.querySelectorAll(".loading").forEach((node) => node.remove());
}

start();
