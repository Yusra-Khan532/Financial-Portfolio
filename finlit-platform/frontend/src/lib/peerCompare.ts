// 13 Comparison with peers, "Its closest peers" (developer file 54; founder, 29 Nov 2026: "remove the bubble and see how we can improve the boxes beside it,
// content wise"). The bubble map only said who the peers are and roughly how big; the boxes held three figures. Now: where the company ranks among the
// group on six measures, then one box a peer with the same six figures and one line on how it differs from the company. Every figure is FinLit's screener
// figure (lib/screener METRICS, the Screener's and 14's "In numbers" definitions), the peer list's own figures standing in until it has loaded.
// Describes; never better, worse or advice.
import { own } from "./changeWords";
import { METRICS, fmt, type NumKey, type Row } from "./screener";
import { ordinal } from "./standsPack";

export type PeerKey = "market_cap" | "pe" | "roe" | "sales_cagr" | "debt_to_equity" | "return_1y";
/** The six measures, in the boxes' order: what each measures in words, its short column name and the words for its ends ("largest" / "smallest"). */
export const PEER_MEASURES: { key: PeerKey; col: string; what: string; hi: string; lo: string }[] = [
  { key: "market_cap", col: "Market value", what: "What the stock market values the company at", hi: "largest", lo: "smallest" },
  { key: "pe", col: "P/E", what: "Price for each ₹1 of yearly profit", hi: "highest", lo: "lowest" },
  { key: "roe", col: "ROE", what: "Profit on shareholders' money", hi: "highest", lo: "lowest" },
  { key: "sales_cagr", col: "Sales growth", what: "Sales growth a year, over five years", hi: "fastest", lo: "slowest" },
  { key: "debt_to_equity", col: "Debt/equity", what: "Debt for each ₹1 of owners' money", hi: "most debt", lo: "least debt" },
  { key: "return_1y", col: "1 year", what: "Share price change over one year", hi: "highest", lo: "lowest" },
];
export const PEER_KEYS: PeerKey[] = PEER_MEASURES.map((m) => m.key);

export type PeerCo = { symbol: string; name: string; v: Record<PeerKey, number | null>; loss: boolean };
type Seed = { symbol: string; name?: string | null; market_cap?: number | null; pe?: number | null; roe?: number | null };

/** A P/E of zero or below is a loss, not a price for a profit: that company has no P/E. */
const usable = (k: PeerKey, v: unknown): v is number => typeof v === "number" && Number.isFinite(v) && !(k === "pe" && v <= 0);

/** The companies' figures: the screener's row when there is one, else the peer list's own market value, P/E and ROE (the other three stay blank). */
export function peerTable(rows: Row[] | null | undefined, seeds: Seed[]): PeerCo[] {
  const by = new Map((rows ?? []).map((r) => [r.symbol, r]));
  return seeds.map((s) => {
    const r = by.get(s.symbol);
    const raw = (k: PeerKey): unknown => (r ? (r as unknown as Record<string, unknown>)[k] : k === "market_cap" ? s.market_cap : k === "pe" ? s.pe : k === "roe" ? s.roe : null);
    const v = Object.fromEntries(PEER_KEYS.map((k) => [k, usable(k, raw(k)) ? (raw(k) as number) : null])) as Record<PeerKey, number | null>;
    const pe = raw("pe");
    return { symbol: s.symbol, name: (r?.name || s.name || s.symbol) as string, v, loss: typeof pe === "number" && pe <= 0 };
  });
}

export const fmtPeer = (k: PeerKey, v: number | null | undefined): string => (v == null ? "–" : fmt(METRICS[k as NumKey], v));

/** Where one company sits on a measure: 1 = the largest value; `n` counts the companies with a figure. Ties share the better place. */
export function rankOn(cos: PeerCo[], k: PeerKey, symbol: string): { rank: number; n: number } | null {
  const me = cos.find((c) => c.symbol === symbol)?.v[k];
  if (me == null) return null;
  const vals = cos.map((c) => c.v[k]).filter((x): x is number => x != null);
  return { rank: vals.filter((x) => x > me).length + 1, n: vals.length };
}
/** "Largest of 6", "2nd largest of 6", "2nd smallest of 6", "Smallest of 6", counted from the nearer end; for a loss, "A loss, so no P/E". */
export function rankWord(cos: PeerCo[], k: PeerKey, symbol: string): string {
  const m = PEER_MEASURES.find((x) => x.key === k)!, c = cos.find((x) => x.symbol === symbol);
  if (k === "pe" && c?.loss) return "A loss, so no P/E";
  const r = rankOn(cos, k, symbol);
  if (!r) return "No figure";
  if (r.n === 1) return "The only one with a figure";
  const cap = (s: string) => s[0].toUpperCase() + s.slice(1);
  if (r.rank === 1) return `${cap(m.hi)} of ${r.n}`;
  if (r.rank === r.n) return `${cap(m.lo)} of ${r.n}`;
  // counted from the nearer end: "2nd highest of 6", "2nd lowest of 6" (not "5th highest")
  return r.rank <= Math.ceil(r.n / 2) ? `${ordinal(r.rank)} ${m.hi} of ${r.n}` : `${ordinal(r.n - r.rank + 1)} ${m.lo} of ${r.n}`;
}
/** The other companies' lowest and highest figure on a measure ("others 3.6×–57.2×"). */
export function othersRange(cos: PeerCo[], k: PeerKey, symbol: string): string | null {
  const vals = cos.filter((c) => c.symbol !== symbol).map((c) => c.v[k]).filter((x): x is number => x != null);
  if (!vals.length) return null;
  const lo = Math.min(...vals), hi = Math.max(...vals);
  if (lo === hi) return `others ${fmtPeer(k, lo)}`;
  // Task #725 (change 15): one unit in each range: when the top is in lakh crore, the bottom is too ("₹0.18 L Cr to ₹2.07 L Cr", not "₹17,506 Cr to ₹2.07 L Cr")
  const loText = k === "market_cap" && /L Cr/.test(fmtPeer(k, hi)) && !/L Cr/.test(fmtPeer(k, lo)) && lo >= 1000 ? `₹${(lo / 1e5).toFixed(2)} L Cr` : fmtPeer(k, lo);
  return `others ${loText.replace(/ /g, "\u00a0")} to ${fmtPeer(k, hi).replace(/ /g, "\u00a0")}`;   // an amount never breaks between its figure and its unit
}

const SAY: Record<Exclude<PeerKey, "market_cap" | "return_1y">, [string, string]> = {
  pe: ["is priced at more times its profit", "is priced at fewer times its profit"],
  roe: ["earns more on shareholders' money", "earns less on shareholders' money"],
  sales_cagr: ["has grown its sales faster", "has grown its sales more slowly"],
  debt_to_equity: ["carries more debt for its owners' money", "carries less debt for its owners' money"],
};
/** A one-year return in words, the peer against the company. */
function yearWords(p: number, me: number): string {
  if (p > me) return p >= 0 ? (me >= 0 ? "saw its share price rise more over the year" : "saw its share price rise over the year") : "saw its share price fall less over the year";
  return p < 0 ? (me < 0 ? "saw its share price fall more over the year" : "saw its share price fall over the year") : "saw its share price rise less over the year";
}
/** The size of a peer against the company: "11% of Reliance's market value" / "1.4 times Reliance's market value". */
export function sizeWords(peerCap: number | null, meCap: number | null, meName: string): string | null {
  if (peerCap == null || meCap == null || meCap <= 0) return null;
  const r = peerCap / meCap;
  return r < 1 ? `${r >= 0.1 ? Math.round(r * 100) : Math.max(1, Math.round(r * 1000) / 10)}% of ${own(meName)} market value` : `${r < 10 ? r.toFixed(1) : Math.round(r)} times ${own(meName)} market value`;
}

/** How a peer differs from the company, in one line: its size, then the two measures where they sit furthest apart among the group (at most), each with
 *  both figures ("IOC is 11% of Reliance's market value, is priced at fewer times its profit (4.3× against 23.0×) and …"). Null when nothing can be said. */
export function againstLine(cos: PeerCo[], peer: string, me: string, meName: string, peerName: string): string | null {
  const p = cos.find((c) => c.symbol === peer), m = cos.find((c) => c.symbol === me);
  if (!p || !m) return null;
  const parts: string[] = [];
  const sz = sizeWords(p.v.market_cap, m.v.market_cap, meName);
  if (sz) parts.push(`is ${sz}`);
  const gaps = (["pe", "roe", "sales_cagr", "debt_to_equity", "return_1y"] as PeerKey[]).map((k) => {
    const a = p.v[k], b = m.v[k], ra = rankOn(cos, k, peer), rb = rankOn(cos, k, me);
    if (a == null || b == null || !ra || !rb || a === b) return null;
    const close = k === "debt_to_equity" ? Math.abs(a - b) < 0.1 : k === "pe" ? Math.abs(a - b) / Math.max(a, b) < 0.1 : Math.abs(a - b) < 1;
    if (close) return null;
    return { k, a, b, gap: Math.abs(ra.rank - rb.rank) / Math.max(1, ra.n - 1) };
  }).filter((x): x is { k: PeerKey; a: number; b: number; gap: number } => x != null).sort((x, y) => y.gap - x.gap).slice(0, 2);
  for (const g of gaps) {
    const both = `${fmtPeer(g.k, g.a)} against ${fmtPeer(g.k, g.b)}`;
    parts.push(g.k === "return_1y" ? `${yearWords(g.a, g.b)} (${both})` : `${SAY[g.k as keyof typeof SAY][g.a > g.b ? 0 : 1]} (${both})`);
  }
  if (!parts.length) return null;
  return `${peerName} ${parts.length > 1 ? `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}` : parts[0]}.`;
}

/** The peers in the chosen order: a measure largest first (blanks last), or the list's own order. */
export function sortPeers(cos: PeerCo[], by: PeerKey | "list"): PeerCo[] {
  if (by === "list") return cos.slice();
  return cos.slice().sort((a, b) => (b.v[by] ?? -Infinity) - (a.v[by] ?? -Infinity));
}
