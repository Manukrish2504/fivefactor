// Turns raw numbers into the words and figures shown on the page. Ratios are fractions: 0.05 is 5%.

const MINUS = "\u2212"; // a real minus sign, the same width as a plus
const MISSING = "–";

function fixed(value, decimals) {
  return Math.abs(value).toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

/** Sign for a value after rounding, so -0.001 does not show as "−0.00". */
function signOf(value, decimals, plus) {
  const rounded = Number(value.toFixed(decimals));
  if (rounded < 0) return MINUS;
  return plus && rounded > 0 ? "+" : "";
}

export function number(value, decimals = 2) {
  return value == null ? MISSING : signOf(value, decimals, false) + fixed(value, decimals);
}

export function signed(value, decimals = 2) {
  return value == null ? MISSING : signOf(value, decimals, true) + fixed(value, decimals);
}

export function percent(value, decimals = 1) {
  return value == null ? MISSING : `${number(value * 100, decimals)}%`;
}

export function signedPercent(value, decimals = 1) {
  return value == null ? MISSING : `${signed(value * 100, decimals)}%`;
}

/** Difference between two percentages, in percentage points. */
export const signedPoints = (value, decimals = 1) => `${signed(value * 100, decimals)} pts`;

export const coins = (value) => `DC ${number(value, 0)}`;
export const signedCoins = (value) => signed(value, 0);
export const millions = (value) => `${number(value / 1e6, 1)}M`;

/** "2026-12-24" -> "24 Dec 2026". Read as UTC so the day never shifts. */
export function day(isoDate) {
  return new Date(`${isoDate}T00:00:00Z`).toLocaleDateString("en-GB", {
    day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
  });
}

/**
 * Did the system get worse without a piece? Then that piece helped.
 * `change` is the Sharpe change after removing it; under 0.02 is too small to call.
 */
export function judgeRemoval(change) {
  if (Math.abs(change) < 0.02) return { style: "neutral", word: "≈ Little difference" };
  return change < 0 ? { style: "helped", word: "✓ Helped" } : { style: "hurt", word: "✕ Hurt" };
}
