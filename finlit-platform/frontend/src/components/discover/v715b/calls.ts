// Task #715 part B (01 §10, 04 §1.2): the pure rules of Earnings calls, tested in calls.test.ts.
import { count, slug } from "./format";

/** The topic page: /discover/calls/<slug>, slug = label lower-case, "&" -> "and", other signs -> "-" ("management-guidance-and-outlook", as live). */
export const topicPath = (label: string) => `/discover/calls/${slug(label.replace(/^(Call|Results):\s*/, ""))}`;

const ORDER = ["Positive", "Mixed", "Negative"] as const;
/** The tone bar's parts (positive / mixed / negative), from the server's counts; empty when the counts are not there. */
export function toneShares(t: Record<string, number> | undefined | null): { k: string; n: number }[] {
  if (!t) return [];
  return ORDER.filter((k) => (t[k] ?? 0) > 0).map((k) => ({ k, n: t[k] }));
}
/** "903 positive · 60 mixed", from the counts or from a topic's companies. */
export function toneLine(src: Record<string, number> | { tone: { label: string | null } }[]): string {
  const t: Record<string, number> = Array.isArray(src)
    ? src.reduce((a, r) => { const l = r.tone.label; if (l) a[l] = (a[l] ?? 0) + 1; return a; }, {} as Record<string, number>) : src;
  return ORDER.filter((k) => (t[k] ?? 0) > 0).map((k) => `${count(t[k])} ${k.toLowerCase()}`).join(" · ");
}
/** A quote as shown: a speaker's name before it taken off (live fault E19: "Prasanna D: ..."), in curly quotes, "…" when the sentence is cut. */
export function cleanQuote(q: string | null | undefined): string | null {
  if (!q) return null;
  let s = q.trim().replace(/\s+/g, " ");
  s = s.replace(/^(?:(?:Mr|Ms|Mrs|Dr)\.?\s+)?[A-Z][\w.'-]*(?:\s+[A-Z][\w.'-]*){1,3}\s*:\s+(?=\S)/, "");
  s = s.replace(/^["“]+|["”]+$/g, "").trim();
  if (!s) return null;
  return "“" + s + (/[.?!…]$/.test(s) ? "" : "…") + "”";
}
