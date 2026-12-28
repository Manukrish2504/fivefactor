// What a visitor sees while the data loads: the Today screen's dots, large and centred, with real progress.

import { el, svg } from "./dom.js";

/** Returns the node to show and `progress(done, total)` to move the bar. */
export function loadingScreen() {
  // The same 100-dot spiral as the Today screen. A wave runs outward: cash, about to buy, invested.
  const dots = Array.from({ length: 100 }, (_, k) => {
    const radius = 9.7 * Math.sqrt(k + 0.5), angle = k * 2.39996;
    return svg("circle", { cx: (radius * Math.cos(angle)).toFixed(1), cy: (radius * Math.sin(angle)).toFixed(1), r: 6.2, style: `animation-delay:${k * 16}ms` });
  });
  const fill = el("i");
  const meter = el("div", { class: "load-bar", role: "progressbar", "aria-label": "Loading", "aria-valuemin": 0, "aria-valuemax": 100, "aria-valuenow": 0 }, fill);
  const count = el("p", { class: "soft" }, "Waking the server");

  return {
    node: el("section", { class: "loading", "aria-busy": "true" },
      svg("svg", { class: "cluster", viewBox: "-104 -104 208 208", "aria-hidden": "true" }, ...dots),
      el("h1", {}, "Weighing five factors"),
      el("p", { class: "plan" }, "Then one decision: buy, sell, hold or stay out."),
      meter,
      count,
      el("p", { class: "soft load-slow" }, "The first visit after a quiet spell takes a few seconds.")),
    progress(done, total) {
      fill.style.transform = `scaleX(${done / total})`;
      meter.setAttribute("aria-valuenow", Math.round((100 * done) / total));
      count.textContent = `Loaded ${done} of ${total}: the latest decision and both backtests`;
    },
  };
}
