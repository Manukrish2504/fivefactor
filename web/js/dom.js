// Small helpers for building page elements. Text always goes in as text, never as HTML,
// so nothing from the API can inject markup.

export const byId = (id) => document.getElementById(id);

/** el("p", {class: "note"}, "Hello") -> <p class="note">Hello</p>. onclick etc. become listeners. */
export function el(tag, attributes = {}, ...children) {
  return build(document.createElement(tag), attributes, children);
}

/** Same as el(), for SVG elements. */
export function svg(tag, attributes = {}, ...children) {
  return build(document.createElementNS("http://www.w3.org/2000/svg", tag), attributes, children);
}

function build(node, attributes, children) {
  for (const [name, value] of Object.entries(attributes)) {
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value);
  }
  node.append(...children);
  return node;
}

/** A table from header labels and rows of cells (strings or elements). Right-aligns after column one. */
export function table(caption, headers, rows) {
  return el("table", {},
    el("caption", { class: "visually-hidden" }, caption),
    el("thead", {}, el("tr", {}, ...headers.map((text) => el("th", { scope: "col" }, text)))),
    el("tbody", {}, ...rows.map(tableRow)));
}

export function tableRow(cells) {
  const [first, ...rest] = cells;
  return el("tr", {}, el("th", { scope: "row" }, first), ...rest.map((cell) => el("td", {}, cell)));
}

/**
 * A bar that grows right from the centre when positive and left when negative.
 * `limit` is the value at either end. Always shown beside its number, so it is hidden from screen readers.
 */
export function divergingBar(value, limit = 1, extraClass = "") {
  const width = Math.min(Math.abs(value) / limit, 1) * 50;
  const side = value < 0 ? "negative" : "positive";
  return el("span", { class: `diverging ${extraClass}`, "aria-hidden": "true" },
    el("span", { class: `diverging-fill ${side}`, style: `width:${width}%` }));
}

const ACTION_ICONS = { BUY: "▲", SELL: "▼", HOLD: "■", "STAY OUT": "○" };

export function actionPill(action) {
  return el("span", { class: `action-pill action-${action.replace(" ", "-").toLowerCase()}` },
    el("span", { "aria-hidden": "true" }, ACTION_ICONS[action] ?? ""), ` ${action}`);
}

/** Factor display names, short enough for tables. */
export const FACTOR_NAMES = {
  trend: "Trend",
  pullback: "Pullback",
  calm: "Calm",
  macro: "Macro pressure",
  attention: "Crash attention",
};
