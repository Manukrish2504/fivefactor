// Number formats and plain words shared by the screens. No page elements are made here.

const MINUS = "\u2212";
const digits = (value, places) => Math.abs(value).toLocaleString("en-US", { minimumFractionDigits: places, maximumFractionDigits: places });
const sign = (value, places, plus) => {
  const rounded = Number(value.toFixed(places));
  return rounded < 0 ? MINUS : plus && rounded > 0 ? "+" : "";
};

/** 1234.5 -> "1,234.50"; negatives get a real minus sign. */
export const number = (value, places = 2) => sign(value, places, false) + digits(value, places);
/** Like number(), with a plus sign on gains. */
export const signed = (value, places = 2) => sign(value, places, true) + digits(value, places);
/** 0.041 -> "4.1%". */
export const percent = (value, places = 1) => `${number(value * 100, places)}%`;
export const signedPercent = (value, places = 1) => `${signed(value * 100, places)}%`;
/** 1280000 -> "₹12.8 lakh" (1 lakh = 100,000). */
export const lakhs = (rupees) => `₹${number(rupees / 1e5, 1)} lakh`;
/** 109094 -> "+₹109,094". */
export const rupees = (value) => signed(value, 0).replace(/^(\D?)/, "$1₹");
export const capital = (text) => text.charAt(0).toUpperCase() + text.slice(1);

/** "2026-12-24" -> "24 Dec 2026". */
export const day = (iso) => new Date(`${iso}T00:00:00Z`)
  .toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

export const FACTORS = ["trend", "pullback", "calm", "macro", "attention"];
export const FACTOR_NAMES = {
  trend: "Trend",
  pullback: "Pullback",
  calm: "Calm",
  macro: "Macro pressure",
  attention: "Crash attention",
};

/**
 * The engine's reason as one sentence. The size part ("Score +0.34 asks for 89%...: buy.")
 * is shown elsewhere and the factor numbers sit in the bars, so both are dropped here.
 */
export function why(reason) {
  const text0 = reason.replace(/^(?:Score|Claude asks).*?: [a-z, ]+\. /, "");
  if (reason.startsWith("Claude asks")) return text0; // Claude's own words, left as written
  let text = text0;
  const bits = text.split("; ").map((bit) => bit.replace(/ \([+-][\d.]+\)/g, "").replace(/^a sharp/, "there was a sharp").trim());
  if (bits.length > 1) {
    const last = bits.pop();
    text = bits.join(", ") + (bits.length > 1 ? ", and " : " and ") + last;
  } else {
    [text] = bits;
  }
  return `${capital(text.replace(/\.$/, ""))}.`;
}

/**
 * Did removing a piece help or hurt? `change` is the Sharpe of the run without it minus
 * the full system's, so a drop means the piece was earning its place.
 */
export function judge(change) {
  if (Math.abs(change) < 0.02) return { word: "Little difference", style: "chip flat" };
  return change < 0 ? { word: "Helped", style: "chip" } : { word: "Hurt", style: "chip warn" };
}
