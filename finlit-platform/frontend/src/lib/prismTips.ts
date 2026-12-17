// Task #660 part X (the 13 Dec v2 pack, rows 14-3, 14-i1, 14-i2 and 14-i3, on the Prism report /prism/<symbol>): the plain words of the report's
// technical signals and the short explanations behind its i buttons, written once.
// - 14-3: each signal is named in plain words by its key (the stored report's own label is the fallback for a key not listed here), so a report stored
//   before this change reads the same. No threshold, weight, point or band edge is shown: a note that states one of the model's cut-offs loses it.
// - 14-i1: one short line per signal, no thresholds. 14-i2: the five-year growth rates. 14-i3: the sector benchmark of the valuation multiples.
// Every line describes, never advises. They open in the shared popover (components/Info.tsx) on hover, keyboard focus and tap alike.
import type { Glossary } from "./api";
import type { TechHorizon } from "./prismTechnical";

export type Horizon = "st" | "lt";
type Words = { name: string; tip: string };

/** Signals with the same name and meaning in both horizons. */
const BOTH: Record<string, Words> = {
  rs_rating: { name: "Strength against the index", tip: "How the share did against its Nifty index over the period, allowing for how closely it usually moves with that index." },
  sector: { name: "Strength against its sector", tip: "How the share did against the index of its own sector over the period." },
};

/** Short term (the last 5 to 20 sessions). */
const ST: Record<string, Words> = {
  ...BOTH,
  ema_stack: { name: "Short-term averages lined up", tip: "Whether the share's short-term average prices are stacked in order: the quickest on top in a steady rise, at the bottom in a steady fall." },
  price_ema20: { name: "Price against its short-term average", tip: "Whether the price is above or below its average of the past few weeks, and which way that average is heading." },
  macd: { name: "Daily momentum", tip: "Whether a quicker average of daily prices is pulling away from a slower one, upward or downward." },
  rsi: { name: "Daily gains against losses", tip: "How the size of the recent rising days compares with the size of the recent falling days." },
  obv: { name: "Volume on rising and falling days", tip: "Whether more shares changed hands on the days the price rose or on the days it fell, lately." },
  extension: { name: "Distance from the short-term average", tip: "How far the price has moved from its short-term average, measured against its usual daily range." },
  consolidation: { name: "Pauses near the short-term average", tip: "Whether the price has been resting close to its quickest average, as it often does within an orderly trend." },
  squeeze: { name: "Narrowing price swings", tip: "Whether the daily price swings have become narrow, or have widened again after a narrow spell." },
  gap: { name: "Gap at the open", tip: "Whether the latest session opened clearly above or below the previous day's close." },
  candles: { name: "Shape of recent trading days", tip: "What the latest days' open, high, low and close show together, such as a long tail or a wide body." },
  sfp: { name: "Failed break of a recent high or low", tip: "Whether the price went past a recent high or low and then fell back inside it." },
  leadership: { name: "Falls against the index", tip: "Whether the share has fallen less or more than its index from its recent high." },
  value_migration: { name: "Shift in the busiest price level", tip: "Whether the price level where most trading happened has moved up or down since the previous swing." },
};

/** Long term (the last 6 to 18 months). */
const LT: Record<string, Words> = {
  ...BOTH,
  stage: { name: "Stage of the price cycle", tip: "Which stage of a price cycle the share is in: basing, advancing, topping or declining." },
  leadership: { name: "Leading or lagging the index", tip: "Whether the share's strength against its index is near its high or its low of the past year." },
  price_ema200: { name: "Price against its long-term average", tip: "Whether the price is above or below its long-term average, and by how much." },
  volume_persistence: { name: "Heavy trading after a breakout", tip: "Whether busier than usual trading has carried on in the sessions after the price broke out of a range." },
  sfp: { name: "Failed break of a major high or low", tip: "Whether the price went past a major high or low and then fell back inside it." },
  ema200_slope: { name: "Direction of the long-term average", tip: "Which way the long-term average price has been heading in recent weeks." },
  ema50_200: { name: "Medium-term average against the long-term one", tip: "Whether the medium-term average price is above or below the long-term average price." },
  weekly_rsi: { name: "Weekly gains against losses", tip: "How the size of the recent rising weeks compares with the size of the recent falling weeks." },
  weekly_macd: { name: "Weekly momentum", tip: "Whether a quicker average of weekly prices is pulling away from a slower one, upward or downward." },
  structure: { name: "Place in the 52-week range", tip: "Where the price sits between its highest and its lowest close of the past 52 weeks." },
  obv_trend: { name: "Volume on rising and falling days, long term", tip: "Whether more shares have changed hands on rising days than on falling days, over several months." },
  ema100_200: { name: "Long-term averages lined up", tip: "Whether the two long-term average prices are stacked in order: the quicker one on top in a long rise, below in a long fall." },
};

const WORDS: Record<Horizon, Record<string, Words>> = { st: ST, lt: LT };

/** The plain name of a signal, or null for a key this list does not know (the caller then shows the report's own label). */
export const signalName = (key: string, h: Horizon): string | null => WORDS[h][key]?.name ?? null;
/** The i of a signal (14-i1), or null for a key this list does not know. */
export function signalTip(key: string, h: Horizon): Glossary | null {
  const w = WORDS[h][key];
  return w ? { key: `tip.prism.signal.${h}.${key}`, label: w.name, what: w.tip } : null;
}
/** Every key with plain words, per horizon (for the tests). */
export const SIGNAL_KEYS: Record<Horizon, string[]> = { st: Object.keys(ST), lt: Object.keys(LT) };

/** A signal's note without the model's cut-offs and settings (14-3, "no thresholds"): "exceeded 1.2 times their 50-day average volume" says it
 *  traded well above its average volume; "RSI (14)" loses the look-back length. The reading itself (a price, a percentage, a count) stays. */
export function withoutRules(text: string): string {
  return text
    .replace(/\bexceeded \d+(?:\.\d+)? times their (?:\d+-day )?average volume\b/g, "traded well above their average volume")
    .replace(/\b(RSI) \(\d+\)(?=:)/g, "$1");
}

/** "All 14 signals available" or "12 of 14 signals available" (14-3: the count in plain words); null when the report counts none. */
export function signalCount(h: Pick<TechHorizon, "availableCount" | "requiredCount">, noun = "signals"): string | null {
  if (h.requiredCount <= 0) return null;
  const n = noun ? ` ${noun}` : "";
  return h.availableCount >= h.requiredCount ? `All ${h.requiredCount}${n} available` : `${h.availableCount} of ${h.requiredCount}${n} available`;
}

/** 14-i2: the growth rate over several years ("Revenue CAGR (5-year)"). The years come from the label; five when it does not say. */
const NUM_WORD: Record<number, string> = { 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten" };
export const CAGR_METRICS = new Set(["SALES_CAGR", "PROFIT_CAGR"]);
export function cagrTip(label: string): Glossary {
  const n = Number(/\((\d+)-year\)/.exec(label)?.[1] ?? 5);
  return { key: "tip.prism.cagr", label, what: `Average yearly growth over ${NUM_WORD[n] ?? n} years.`, read: "The steady yearly rate that takes the first year's figure to the latest one." };
}

/** 14-i3: the benchmark column of the valuation multiples (P/E, P/B, EV/EBITDA). */
export const BENCH_TIP: Record<"sector" | "peers", Glossary> = {
  sector: { key: "tip.prism.bench.sector", label: "Sector benchmark", what: "The middle value for companies in the same sector, to compare against." },
  peers: { key: "tip.prism.bench.peers", label: "Peer group median", what: "The middle value for the company's peer group, to compare against." },
};
