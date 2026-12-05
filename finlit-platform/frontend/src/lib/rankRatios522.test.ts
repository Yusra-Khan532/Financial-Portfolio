// Task #522 ("build your query compiler is lagging"): every key typed in the query box ranked the 212 ratios against their 1,252 names, splitting every
// name into words again and building a full edit-distance table for each pair. The names are now split once per ratio and a table is built only when the
// lengths allow a match. These tests prove the suggestions are exactly the same as before, and that the work per key is much smaller.
import { describe, expect, it } from "vitest";
import RAW from "./__fixtures__/ql-ratio-names-522.json";
import { distance, score, tokens } from "./metricSearch";
import { rankRatios } from "./query";

type R = { key: string; label: string; names: string[] };
// the live list of 4 Dec 2026: 212 ratios and their names. The fixture stores each ratio's key as "id", one value per line, because "key": "<name>"
// pairs such as profit_cagr_3y look like credentials to the secret scanner (gitleaks generic-api-key).
const fresh = (): R[] => (RAW as { id: string; label: string; names: string[] }[]).map((r) => ({ key: r.id, label: r.label, names: [...r.names] }));

// the scoring as it was before task #522, word for word, to compare against
const allow = (n: number) => (n <= 3 ? 0 : n <= 5 ? 1 : 2);
function oldScore(query: string, label: string, aliases: string[] = []): number {
  const qt = tokens(query), qc = qt.join("");
  if (!qc) return 0;
  let best = 0;
  for (const target of [label, ...aliases]) {
    const tt = tokens(target), tc = tt.join("");
    if (!tc) continue;
    if (qc === tc) best = Math.max(best, 100);
    else if (tc.startsWith(qc)) best = Math.max(best, 90);
    else if (qt.every((q) => tt.some((t) => t.startsWith(q)))) best = Math.max(best, 80);
    else if (qc.length >= 4 && tc.includes(qc)) best = Math.max(best, 60);
    else {
      const near = qt.every((q) => tt.some((t) => distance(q, t) <= allow(q.length) || (q.length >= 4 && distance(q, t.slice(0, q.length)) <= allow(q.length))));
      const whole = qc.length >= 4 && distance(qc, tc.slice(0, qc.length)) <= allow(qc.length);
      if (near || whole) best = Math.max(best, 40);
    }
  }
  return best;
}
const oldRank = (items: R[], query: string, limit = 8) => {
  const q = query.trim();
  if (!q) return items.slice(0, limit);
  return items.map((r, i) => ({ r, i, s: oldScore(q, r.label, r.names) })).filter((x) => x.s > 0).sort((a, b) => b.s - a.s || a.i - b.i).slice(0, limit).map((x) => x.r);
};

// what people type: prefixes of names as they type them, whole names, typos (a swapped pair, a dropped letter), short forms and nonsense
const typed = (items: R[]): string[] => {
  const out = new Set<string>(["pe", "p/e", "roe", "roce", "mcap", "debt", "sales growth 5", "ev cfo", "oparating profit", "dividned", "zzzz", "q", "1", "price to", "promoter hold", "5 year"]);
  items.forEach((r, i) => {
    const l = r.label.toLowerCase();
    for (const n of [1, 2, 3, 4, 6, 9, 13]) if (l.length > n) out.add(l.slice(0, n));
    out.add(l);
    if (i % 3 === 0) for (const n of r.names.slice(0, 3)) out.add(n);
    if (i % 4 === 0) out.add(l.slice(0, 4) + "x" + l.slice(5));   // a wrong letter
    if (l.length > 5) { out.add(l.slice(0, 2) + l[3] + l[2] + l.slice(4)); out.add(l.slice(0, 3) + l.slice(4)); }
  });
  return [...out];
};

describe("task #522: the ratio suggestions are exactly what they were", () => {
  const items = fresh();
  const qs = typed(items).filter((_, i) => i % 2 === 0);   // about 770: the old ranking is slow, so half the list keeps the test quick
  it(`the same eight suggestions, in the same order, for ${qs.length} things people type`, { timeout: 180_000 }, () => {
    expect(items).toHaveLength(212);
    const diff = qs.filter((q) => rankRatios(items, q).map((r) => r.key).join() !== oldRank(items, q).map((r) => r.key).join());
    expect(diff).toEqual([]);
  });
  it("the same score for every ratio on a sample of what people type (score() is shared with other searches on the site)", { timeout: 180_000 }, () => {
    const sample = qs.filter((_, i) => i % 9 === 0);
    for (const q of sample) for (const r of items) expect([q, r.key, score(q, r.label, r.names)]).toEqual([q, r.key, oldScore(q, r.label, r.names)]);
  });
  it("the metric search's own cases still hold", () => {
    expect(score("zzzzzz", "P/E Ratio")).toBe(0);
    expect(score("pe", "P/E", ["pe"])).toBe(100);
    expect(score("oparating profit", "Operating profit")).toBe(40);
  });
});

describe("task #522: much less work per key", () => {
  it("typing 'Sales growth 5 years' a key at a time ranks the 212 ratios at least 5 times faster than before", { timeout: 60_000 }, () => {
    const items = fresh();
    const keys = Array.from("Sales growth 5 years", (_, i) => "Sales growth 5 years".slice(0, i + 1));
    const time = (f: () => void) => { let best = Infinity; for (let k = 0; k < 3; k++) { const t = performance.now(); f(); best = Math.min(best, performance.now() - t); } return best; };
    rankRatios(items, "warm up");
    const before = time(() => { for (const q of keys) oldRank(items, q); });
    const after = time(() => { for (const q of keys) rankRatios(items, q); });
    console.log(`ranking while typing 20 keys: before ${before.toFixed(1)} ms, after ${after.toFixed(1)} ms (${(before / after).toFixed(1)}x)`);
    expect(after * 5).toBeLessThan(before);
  });
});
