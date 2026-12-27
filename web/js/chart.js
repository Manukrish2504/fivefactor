// A line chart you can read day by day with the mouse, a finger or the arrow keys.
// Lines are drawn on a 1000 x 1000 box that stretches to fit; labels are placed by
// percentage, so the type never stretches with it.

import { el, svg } from "./dom.js";

/** Round axis values that cover lo..hi in about `count` steps. */
function ticks(lo, hi, count = 4) {
  const rough = (hi - lo) / count || 1;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= rough);
  const out = [];
  for (let i = Math.floor(lo / step); i <= Math.ceil(hi / step); i++) out.push(i * step);
  return out;
}

/**
 * series: [{ values, color, wide }], all the same length as `dates` ("YYYY-MM-DD").
 * format: turns an axis value into its label.
 * onRead(index): called whenever the reader moves, so the caller can update its legend.
 * Returns the chart element; the reader starts on `start` (default: the last day).
 */
export function lineChart({ series, dates, format, onRead, label, start }) {
  const all = series.flatMap((s) => s.values);
  const axis = ticks(Math.min(...all), Math.max(...all));
  const lo = axis[0], hi = axis.at(-1), last = dates.length - 1;
  const x = (i) => (i / last) * 100; // percent across
  const y = (value) => ((hi - value) / (hi - lo)) * 100; // percent down

  const yLabels = axis.map((value) => el("div", { class: "y", style: `top:${y(value)}%` }, el("span", {}, format(value))));
  const xLabels = [];
  let lastLeft = -99;
  dates.forEach((date, i) => {
    const year = date.slice(0, 4), left = x(i);
    if ((i === 0 || year !== dates[i - 1].slice(0, 4)) && left - lastLeft > 7 && left < 97) {
      xLabels.push(el("span", { class: xLabels.length % 2 ? "x" : "x alt", style: `left:${left}%` }, year));
      lastLeft = left;
    }
  });

  const lines = series.map(({ values, color, wide }) => svg("path", {
    d: `M${values.map((value, i) => `${(x(i) * 10).toFixed(1)} ${(y(value) * 10).toFixed(1)}`).join("L")}`,
    stroke: color,
    style: wide ? "stroke-width:3" : "",
  }));
  const hair = el("div", { class: "hair" });
  const beads = series.map(({ color }) => el("span", { class: "bead", style: `background:${color}` }));
  const slider = el("input", { type: "range", min: 0, max: last, "aria-label": label });

  function read(index) {
    const i = Math.max(0, Math.min(last, index));
    hair.style.left = `${x(i)}%`;
    beads.forEach((bead, n) => { bead.style.left = `${x(i)}%`; bead.style.top = `${y(series[n].values[i])}%`; });
    slider.value = i;
    slider.setAttribute("aria-valuetext", onRead(i));
  }
  slider.addEventListener("input", () => read(Number(slider.value)));
  slider.addEventListener("mousemove", (event) => {
    const box = slider.getBoundingClientRect();
    read(Math.round(((event.clientX - box.left) / box.width) * last));
  });

  const plot = el("div", { class: "plot" },
    ...yLabels, ...xLabels,
    svg("svg", { viewBox: "0 0 1000 1000", preserveAspectRatio: "none", "aria-hidden": "true" }, ...lines),
    hair, ...beads, slider);
  read(start ?? last);
  return plot;
}
