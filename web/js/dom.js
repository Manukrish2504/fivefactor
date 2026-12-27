// Small helpers for building page elements. Text always goes in as text, never as HTML,
// so nothing from the API (or from Claude) can inject markup.

export const byId = (id) => document.getElementById(id);

/** el("p", {class: "soft"}, "Hello") -> <p class="soft">Hello</p>. onclick etc. become listeners. */
export function el(tag, attributes = {}, ...children) {
  return build(document.createElement(tag), attributes, children);
}

/** Same as el(), for SVG elements. */
export function svg(tag, attributes = {}, ...children) {
  return build(document.createElementNS("http://www.w3.org/2000/svg", tag), attributes, children);
}

function build(node, attributes, children) {
  for (const [name, value] of Object.entries(attributes)) {
    if (value === false || value == null) continue; // lets callers write {disabled: isLast}
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? "" : value);
  }
  node.append(...children.filter((child) => child != null && child !== false));
  return node;
}

/** A small line icon from one or more SVG path strings, drawn on an 18 x 18 grid. */
export function icon(paths, size = 18) {
  return svg("svg", { width: size, height: size, viewBox: "0 0 18 18", fill: "none", stroke: "currentColor", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" },
    ...[paths].flat().map((d) => svg("path", { d })));
}

/**
 * A row of buttons where exactly one is chosen. `options` is [[value, label], ...].
 * The caller redraws after onChange, so the pressed state comes from `value`.
 */
export function segmented(label, options, value, onChange, style = "") {
  return el("div", { class: `seg ${style}`, role: "group", "aria-label": label },
    ...options.map(([key, text]) =>
      el("button", { type: "button", "aria-pressed": String(key === value), onclick: () => key !== value && onChange(key) }, text)));
}

/**
 * A bar that grows right from the middle when positive and left when negative.
 * `limit` is the value at either end. It always sits beside its number, so screen readers skip it.
 */
export function bar(value, limit = 1, color = "") {
  const size = Math.min(1, Math.abs(value) / limit).toFixed(4);
  return el("span", { class: "div", "aria-hidden": "true" },
    el("i", { class: value < 0 ? "neg" : "pos", style: `transform: scaleX(${size});${color && `background:${color}`}` }));
}

export const chip = (word, style = "chip") => el("span", { class: style }, word);

/** The Final test / Design choice, shared by three screens. */
export function periodPicker(view) {
  return el("div", { class: "pick" }, segmented("Test period",
    [["holdout", "Final test 2009–15"], ["dev", "Design 2016–26"]], view.period, (period) => view.set({ period, day: null }), "lg"));
}

/** The headline row at the top of a screen. */
export function head(title, note, side) {
  return el("div", { class: "head" }, el("div", {}, el("h1", {}, title), el("p", {}, note)), side);
}
