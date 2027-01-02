// Task #660 (F8): a hint says what the reader can do on the screen in their hand. On a touch screen there is no pointer to rest or click with, so the
// words for a mouse become "tap"; with a mouse the words stay as written.
import { PHONE_QUERY } from "./liveWidgets";

export const onTouch = () => typeof window !== "undefined" && typeof window.matchMedia === "function" && !!window.matchMedia(PHONE_QUERY)?.matches;

const RULES: [RegExp, string][] = [
  [/\bpoint at the chart, or focus it and use the arrow keys,?(?=\W|$)/gi, "tap the chart"],
  [/\bhover or use the arrow keys,?(?=\W|$)/gi, "tap the chart"],
  [/\b(?:point at \(or tap\)|point at or tap|point at or focus|hover over|hover|point at|click on|click)\b/gi, "tap"],
];

/** `text` in the words of the screen it is read on. `touch`: the touch screen's own sentence, where swapping the verb is not enough. */
export function touchWords(text: string, touch?: string): string {
  if (!onTouch()) return text;
  if (touch != null) return touch;
  return RULES.reduce((t, [re, w]) => t.replace(re, (m) => (m[0] === m[0].toUpperCase() ? w[0].toUpperCase() + w.slice(1) : w)), text);
}
