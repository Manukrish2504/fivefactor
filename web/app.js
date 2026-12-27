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

const reports = {}; // { dev: report, holdout: report }
let period = "holdout";

async function start() {
  drawPeriodToggles();
  highlightCurrentSection();
  try {
    const [meta, today, dev, holdout] = await Promise.all([
      getJson("/api/meta"),
      getJson("/api/today"),
      getJson("/api/report/dev"),
      getJson("/api/report/holdout"),
    ]);
    Object.assign(reports, { dev, holdout });
    renderHero(meta, today);
    renderHonestResult(holdout);
    setupAnalyst();
    renderFactors(meta, today, reports);
    renderPeriod();
    setupSimulator(meta, dev);
  } catch (error) {
    showLoadError(error);
  }
}

/** Redraw every section that depends on the Design / Final test choice. */
function renderPeriod() {
  const report = reports[period];
  renderBacktest(report, inspectDay);
  renderWhatIfs(report);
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

function choosePeriod(key) {
  if (!reports[key]) return; // still loading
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
