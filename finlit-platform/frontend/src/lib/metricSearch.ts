// Tolerant metric search: "EV / CFO", "ev/cfo", "EV-CFO", "ev cfo" all find EV/CFO. Pure, so it is tested without the page.
const ALIASES: Record<string, string[]> = {
  pe: ["pe", "p/e", "price earnings", "price to earnings"], pb: ["pb", "p/b", "price to book"], ps: ["ps", "price to sales"],
  roe: ["roe", "return on equity"], roce: ["roce", "return on capital employed"], roa: ["roa"], eps: ["eps"], opm: ["opm"], npm: ["npm"],
  operating_margin: ["opm"], net_margin: ["npm"], market_cap: ["mcap", "market size", "market capitalisation"], price: ["cmp", "ltp", "current price"],
  debt_to_equity: ["de", "d/e", "gearing"], interest_coverage: ["icr", "icr"], net_profit: ["pat"], dividend_yield: ["dy", "div yield"],
  op_profit: ["ebitda", "operating profit annual"], ev_ebitda: ["ev ebitda"], ev_cfo: ["ev cfo"],
};
export const tokens = (s: string): string[] => s.toLowerCase().normalize("NFKD").replace(/[̀-ͯ]/g, "").split(/[^a-z0-9]+/).filter(Boolean);

/** Edit distance (insert, delete, replace, swap of neighbours). */
export function distance(a: string, b: string): number {
  const d: number[][] = Array.from({ length: a.length + 1 }, (_, i) => [i, ...Array(b.length).fill(0)]);
  for (let j = 0; j <= b.length; j++) d[0][j] = j;
  for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
    d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
  }
  return d[a.length][b.length];
}
const allow = (n: number) => (n <= 3 ? 0 : n <= 5 ? 1 : 2);

/** A name split into words once, so a long list (the Query builder's 212 ratios and 1,526 names) can be searched on every key without re-splitting it. */
export type Prepared = { tt: string[]; tc: string };
export const prepare = (names: string[]): Prepared[] => names.map((n) => { const tt = tokens(n); return { tt, tc: tt.join("") }; }).filter((p) => p.tc);
/** distance(a, b) <= k, the same answer with far less work: the length gap alone rules most pairs out (the distance is never smaller), k = 0 is plain
 *  equality, and otherwise the table is kept as three reused rows and stops as soon as no cell can come back down to k. */
let R0 = new Int32Array(40), R1 = new Int32Array(40), R2 = new Int32Array(40);
function within(a: string, b: string, k: number): boolean {
  const n = a.length, m = b.length;
  if (Math.abs(n - m) > k) return false;
  if (k === 0) return a === b;
  if (m + 1 > R0.length) { R0 = new Int32Array(m + 1); R1 = new Int32Array(m + 1); R2 = new Int32Array(m + 1); }
  let p2 = R0, p1 = R1, cur = R2, prevMin = 0;
  for (let j = 0; j <= m; j++) p1[j] = j;
  for (let i = 1; i <= n; i++) {
    cur[0] = i;
    let rowMin = i;
    for (let j = 1; j <= m; j++) {
      let v = Math.min(p1[j] + 1, cur[j - 1] + 1, p1[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) v = Math.min(v, p2[j - 2] + 1);
      cur[j] = v;
      if (v < rowMin) rowMin = v;
    }
    if (rowMin > k && prevMin + 1 > k) return false;   // every later cell comes from these two rows plus at least 0 / 1: none can be <= k again
    prevMin = rowMin;
    const t = p2; p2 = p1; p1 = cur; cur = t;
  }
  return p1[m] <= k;
}

/** score() over names prepared once (task #522). qt is tokens(query). */
export function scorePrepared(qt: string[], targets: Prepared[]): number {
  const qc = qt.join("");
  if (!qc) return 0;
  let best = 0;
  for (const { tt, tc } of targets) {
    if (qc === tc) return 100;                                   // the highest score: nothing can beat it
    if (tc.startsWith(qc)) best = Math.max(best, 90);
    else if (qt.every((q) => tt.some((t) => t.startsWith(q)))) best = Math.max(best, 80);
    else if (qc.length >= 4 && tc.includes(qc)) best = Math.max(best, 60);
    else if (best < 40) {                                        // only a typo match is left, worth 40: skip it once 40 is reached
      const near = qt.every((q) => tt.some((t) => within(q, t, allow(q.length)) || (q.length >= 4 && within(q, t.slice(0, q.length), allow(q.length)))));
      const whole = qc.length >= 4 && within(qc, tc.slice(0, qc.length), allow(qc.length));
      if (near || whole) best = 40;
    }
  }
  return best;
}

/** 0 = no match; higher is better. */
export function score(query: string, label: string, aliases: string[] = []): number {
  return scorePrepared(tokens(query), prepare([label, ...aliases]));
}

export function rankMetrics<T extends { key: string; label: string }>(items: T[], query: string): T[] {
  if (!tokens(query).length) return items;
  return items.map((m, i) => ({ m, i, s: score(query, m.label, ALIASES[m.key] || []) })).filter((x) => x.s > 0).sort((a, b) => b.s - a.s || a.i - b.i).map((x) => x.m);
}
export const matchesMetric = (query: string, m: { key: string; label: string }) => score(query, m.label, ALIASES[m.key] || []) > 0;
export const searchMetrics = <T extends { key: string; label: string }>(items: T[], query: string): T[] => rankMetrics(items, query);
