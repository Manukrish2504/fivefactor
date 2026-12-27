// One hand-drawn SVG line chart, used for the equity curve and the simulator.
// It stacks one or more panels that share a date axis, a crosshair and a tooltip.

import { el, svg } from "./dom.js";
import { day } from "./format.js";

const MARGIN = { top: 30, right: 16, bottom: 26, left: 52 };
const PANEL_GAP = 48;
const drawn = new Map(); // container element -> its options, so a resize can redraw

/**
 * options = {
 *   label:  sentence for screen readers,
 *   dates:  ["2023-01-02", ...],
 *   panels: [{ title, height, axisFormat, valueFormat, limit?: {value, label},
 *              series: [{ name, style, values, area? }] }],
 *   onPick: (date) => ...   optional, called when a day is clicked
 * }
 */
export function lineChart(container, options) {
  drawn.set(container, options);
  draw(container, options);
}

window.addEventListener("resize", () => {
  for (const [container, options] of drawn) draw(container, options);
});

function draw(container, options) {
  const { dates, panels, label, onPick } = options;
  const width = container.clientWidth;
  const plotWidth = width - MARGIN.left - MARGIN.right;
  const xAt = (index) => MARGIN.left + (index / (dates.length - 1)) * plotWidth;

  const chart = svg("svg", { width, class: onPick ? "pickable" : "", role: "img", tabindex: "0", "aria-label": label });
  let top = MARGIN.top;
  const scales = panels.map((panel) => {
    const yAt = drawPanel(chart, panel, top, width, xAt);
    top += panel.height + PANEL_GAP;
    return yAt;
  });
  const bottom = top - PANEL_GAP;
  chart.setAttribute("height", bottom + MARGIN.bottom);
  drawYears(chart, dates, xAt, bottom, plotWidth);

  const tooltip = el("div", { class: "chart-tooltip", hidden: "" });
  container.replaceChildren(legend(panels[0].series), chart, tooltip);
  addCrosshair({ chart, tooltip, options, xAt, scales, bottom, width, plotWidth });
}

/** Draws one panel and returns its value -> pixel function. */
function drawPanel(chart, panel, top, width, xAt) {
  const values = panel.series.flatMap((series) => series.values);
  if (panel.limit) values.push(panel.limit.value);
  const ticks = niceTicks(Math.min(...values), Math.max(...values));
  const [low, high] = [ticks[0], ticks.at(-1)];
  const yAt = (value) => top + ((high - value) / (high - low)) * panel.height;

  chart.append(svg("text", { class: "panel-title", x: 0, y: top - 16 }, panel.title));
  for (const tick of ticks) {
    chart.append(
      svg("line", { class: "gridline", x1: MARGIN.left, x2: width - MARGIN.right, y1: yAt(tick), y2: yAt(tick) }),
      svg("text", { class: "axis-text", x: MARGIN.left - 8, y: yAt(tick) + 4, "text-anchor": "end" }, panel.axisFormat(tick)),
    );
  }
  for (const series of panel.series) {
    const line = series.values.map((value, i) => `${xAt(i).toFixed(1)},${yAt(value).toFixed(1)}`).join("L");
    if (series.area) {
      const end = xAt(series.values.length - 1);
      chart.append(svg("path", { class: `area ${series.style}`, d: `M${xAt(0)},${yAt(0)}L${line}L${end},${yAt(0)}Z` }));
    }
    chart.append(svg("path", { class: `line ${series.style}`, d: `M${line}` }));
  }
  if (panel.limit) {
    const y = yAt(panel.limit.value);
    chart.append(
      svg("line", { class: "limit-line", x1: MARGIN.left, x2: width - MARGIN.right, y1: y, y2: y }),
      svg("text", { class: "limit-text", x: MARGIN.left + 6, y: y + 14 }, panel.limit.label),
    );
  }
  return yAt;
}

/** About five round-numbered steps that cover low..high. */
function niceTicks(low, high) {
  const rough = (high - low) / 4;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * power).find((s) => s >= rough);
  const first = Math.floor(low / step);
  const last = Math.ceil(high / step);
  return Array.from({ length: last - first + 1 }, (_, i) => (first + i) * step);
}

/** Labels the first trading day of each calendar year. */
function drawYears(chart, dates, xAt, bottom, plotWidth) {
  const starts = dates.flatMap((date, i) => (i === 0 || date.slice(0, 4) !== dates[i - 1].slice(0, 4) ? [i] : []));
  const minimumGap = 40;
  let lastX = -Infinity;
  for (const index of starts) {
    const x = xAt(index);
    if (x - lastX < minimumGap || x > MARGIN.left + plotWidth - 10) continue;
    chart.append(svg("text", { class: "axis-text", x, y: bottom + 20 }, dates[index].slice(0, 4)));
    lastX = x;
  }
}

function legend(seriesList) {
  return el("ul", { class: "legend" }, ...seriesList.map((series) =>
    el("li", {}, el("span", { class: `line-key ${series.style}` }), series.name)));
}

/** Mouse, touch and arrow keys all move the same crosshair; click or Enter picks the day. */
function addCrosshair({ chart, tooltip, options, xAt, scales, bottom, width, plotWidth }) {
  const { dates, panels, onPick } = options;
  const hairline = svg("line", { class: "crosshair", y1: MARGIN.top, y2: bottom });
  const dots = panels.flatMap((panel) => panel.series.map((series) => svg("circle", { class: `dot ${series.style}`, r: 4.5 })));
  const cursor = svg("g", { visibility: "hidden" }, hairline, ...dots);
  chart.append(cursor);
  let current = dates.length - 1;

  function show(index) {
    current = Math.max(0, Math.min(dates.length - 1, index));
    const x = xAt(current);
    hairline.setAttribute("x1", x);
    hairline.setAttribute("x2", x);
    let dotNumber = 0;
    panels.forEach((panel, p) => panel.series.forEach((series) => {
      const dot = dots[dotNumber++];
      dot.setAttribute("cx", x);
      dot.setAttribute("cy", scales[p](series.values[current]));
    }));
    cursor.setAttribute("visibility", "visible");
    tooltip.replaceChildren(...tooltipContent(day(dates[current]), panels, current));
    tooltip.hidden = false;
    const roomOnRight = x + 16 + tooltip.offsetWidth < width;
    tooltip.style.left = `${roomOnRight ? x + 16 : Math.max(0, x - 16 - tooltip.offsetWidth)}px`;
  }

  function hide() {
    cursor.setAttribute("visibility", "hidden");
    tooltip.hidden = true;
  }

  function indexUnder(event) {
    const x = event.clientX - chart.getBoundingClientRect().left;
    return Math.round(((x - MARGIN.left) / plotWidth) * (dates.length - 1));
  }

  chart.addEventListener("pointermove", (event) => show(indexUnder(event)));
  chart.addEventListener("pointerdown", (event) => show(indexUnder(event)));
  chart.addEventListener("pointerleave", hide);
  chart.addEventListener("blur", hide);
  chart.addEventListener("keydown", (event) => {
    const step = event.shiftKey ? 20 : 1;
    if (event.key === "ArrowLeft") show(current - step);
    else if (event.key === "ArrowRight") show(current + step);
    else if (event.key === "Enter" && onPick) onPick(dates[current]);
    else return;
    event.preventDefault();
  });
  // On touch screens a tap reads the value; jumping away on every tap would be annoying.
  if (onPick) chart.addEventListener("click", (event) => event.pointerType !== "touch" && onPick(dates[current]));
}

function tooltipContent(title, panels, index) {
  const rows = panels.flatMap((panel) => [
    el("p", { class: "tooltip-panel" }, panel.title),
    ...panel.series.map((series) => el("p", {},
      el("span", { class: `line-key ${series.style}` }),
      el("strong", {}, panel.valueFormat(series.values[index])), ` ${series.name}`)),
  ]);
  return [el("p", { class: "tooltip-title" }, title), ...rows];
}
