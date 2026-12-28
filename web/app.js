// Entry point: loads the data once, remembers what is selected, and draws one screen.
// Screens never talk to each other; they get `view` and call view.set() to change it.

import { getJson } from "./js/api.js";
import { byId, el, icon, segmented } from "./js/dom.js";
import { loadingScreen } from "./js/loading.js";
import { todayScreen } from "./js/today.js";
import { backtestScreen } from "./js/backtest.js";
import { riskScreen } from "./js/risk.js";
import { tradesScreen } from "./js/trades.js";
import { tryScreen } from "./js/tryit.js";

const SCREENS = {
  today: { label: "Today", draw: todayScreen, icon: ["M9 2.5v2M9 13.5v2M2.5 9h2M13.5 9h2", "M9 6a3 3 0 1 0 0 6 3 3 0 0 0 0-6"] },
  backtest: { label: "Backtest", draw: backtestScreen, icon: "M2.5 13l4-5 3 3 6-7" },
  risk: { label: "Risk", draw: riskScreen, icon: "M9 2l6 2.5v4c0 3.5-2.5 6-6 7.5-3.5-1.5-6-4-6-7.5v-4z" },
  trades: { label: "Trades", draw: tradesScreen, icon: ["M3 5h12M3 9h12M3 13h12"] },
  try: { label: "Try it", draw: tryScreen, icon: ["M3 5h6M13 5h2M3 13h2M9 13h6", "M11 3v4M7 11v4"] },
};

const data = { meta: null, todays: {}, reports: {} }; // reports[trader][period]
const state = { screen: "today", trader: "rules", period: "holdout", day: null };

async function start() {
  window.addEventListener("hashchange", () => set({ screen: screenFromHash() }));
  state.screen = screenFromHash();
  const tour = byId("tour"), video = byId("tour-video");
  byId("tour-open").onclick = () => { tour.showModal(); video.play().catch(() => {}); };
  tour.onclick = (event) => { if (event.target === tour) tour.close(); }; // a click on the backdrop closes it
  tour.onclose = () => video.pause();

  const loading = loadingScreen();
  byId("screen").replaceChildren(loading.node);
  try {
    data.meta = await getJson("/api/meta");
    const traders = Object.keys(data.meta.traders), total = 1 + 3 * traders.length;
    let done = 1;
    loading.progress(done, total);
    await Promise.all(traders.map((who) => loadTrader(who, () => loading.progress(++done, total))));
    draw();
  } catch (error) {
    const banner = byId("error-banner");
    banner.textContent = error.message;
    banner.hidden = false;
    byId("screen").replaceChildren();
  }
}

/** Claude's reports exist only once it has been asked (`python -m fivefactor ask`); the formula's always do. */
async function loadTrader(who, tick) {
  const get = (path) => getJson(path).finally(tick);
  try {
    const [today, dev, holdout] = await Promise.all([
      get(`/api/today?trader=${who}`),
      get(`/api/report/dev?trader=${who}`),
      get(`/api/report/holdout?trader=${who}`),
    ]);
    data.todays[who] = today;
    data.reports[who] = { dev, holdout };
  } catch (error) {
    if (who === "rules") throw error;
  }
}

const screenFromHash = () => (location.hash.slice(1) in SCREENS ? location.hash.slice(1) : "today");

function set(patch) {
  Object.assign(state, patch);
  if (location.hash.slice(1) !== state.screen) history.replaceState(null, "", `#${state.screen}`);
  draw();
}

const FOCUSABLE = "a, button, input, summary";

function draw() {
  // Every draw rebuilds the screen, so put keyboard focus back on the control in the same place.
  const focused = [...document.querySelectorAll(FOCUSABLE)].indexOf(document.activeElement);
  byId("nav").replaceChildren(...Object.entries(SCREENS).map(([key, { label, icon: paths }]) =>
    el("a", { href: `#${key}`, "aria-current": key === state.screen && "page" }, icon(paths), label)));

  // The Try it screen always runs the formula, so the choice of trader is hidden there.
  byId("trader-pick").hidden = state.screen === "try" || !data.reports.claude;
  byId("trader-toggle").replaceChildren(
    segmented("Who decides", [["rules", "Formula"], ["claude", "Claude"]], state.trader, (trader) => set({ trader }), "pill"));

  const view = {
    ...state,
    meta: data.meta,
    todays: data.todays,
    reports: data.reports,
    report: data.reports[state.trader][state.period],
    traderName: state.trader === "claude" ? "Claude" : "Formula",
    set,
    redraw: draw,
  };
  const main = byId("screen");
  main.className = `screen ${state.screen === "today" ? "today" : ""}`;
  main.replaceChildren(...[SCREENS[state.screen].draw(view)].flat());
  if (focused >= 0) document.querySelectorAll(FOCUSABLE)[focused]?.focus({ preventScroll: true });
}

start();
