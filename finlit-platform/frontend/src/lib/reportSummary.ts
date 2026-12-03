// Task #502, Part D R1 (developer file 44, 2 Dec 2026): "The first two screens are the header and the Prism card. Signed-out visitors see a dash for the
// rating and a locked Prism example, and reach free facts only on screen 3." Change: "A 5-line summary first: price, rating (or 'Sign in free to see
// it'), the 3 strengths and flags from 02, valuation against peers, the latest quarter."
// The five lines are worked out here from data the page already loads (the summary, the financials, the peers and the Prism rating), so the summary costs
// no request of its own. Each line says where its figures come from and when; a line with no figure says why. They describe; none of them advises.
import type { Financials, PeerItem } from "./api";
import { MINUS, nf } from "./format";

export type SumLine = { k: string; v: string; src: string; why?: string };

const pct = (x: number) => (x < 0 ? MINUS : "+") + nf(Math.abs(x), 1) + "%";
const dateOf = (iso: string | null | undefined) => {
  if (!iso) return null;
  const d = new Date(iso);
  return Number.isNaN(+d) ? null : d.toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "Asia/Kolkata" });
};

/** Line 1: the price, its change on the day and when it was traded. */
export function priceLine(price: number | null, change: number | null, changePct: number | null, when: string | null, noPriceWhy?: string | null): SumLine {
  if (price == null) return { k: "Price", v: "Not shown", src: "NSE", why: noPriceWhy ? `No price: ${noPriceWhy}.` : "No price: the exchange sent none for this company." };
  const ch = change != null && changePct != null ? ` · ${(change < 0 ? MINUS : change > 0 ? "+" : "") + nf(Math.abs(change))} (${pct(changePct)}) on the day` : "";
  return { k: "Price", v: `₹${nf(price)}${ch}`, src: when ? `NSE · last trade ${when}` : "NSE" };
}

export type RatingState =
  | { kind: "visitor" } | { kind: "locked"; plan: string } | { kind: "loading" } | { kind: "not-rated"; why?: string | null }
  | { kind: "rated"; score: number; word: string | null; provisional?: boolean };

/** Line 2: FinLit Prism. A visitor is asked to sign in; a signed-in plan without Prism is told which plan has it; a company with no rating says why. */
export function ratingLine(r: RatingState): SumLine {
  const src = "FinLit Prism";
  switch (r.kind) {
    case "visitor": return { k: "Rating", v: "Sign in free to see it", src, why: "FinLit Prism comes with the Gold plan; sign in to see what your plan shows." };
    case "locked": return { k: "Rating", v: `Comes with the ${r.plan} plan`, src };
    case "loading": return { k: "Rating", v: "Reading the rating…", src };
    case "not-rated": return { k: "Rating", v: "Not rated yet", src, why: r.why ?? "FinLit Prism has not rated this company yet." };
    case "rated": return { k: "Rating", v: `${r.score.toFixed(1)} / 100${r.word ? ` · ${r.word}` : ""}${r.provisional ? " · provisional" : ""}`, src };
  }
}

/** Line 3: the three strengths and the red flags of section "Strengths and weaknesses" (their titles, in its order); a count when there are more. */
export function findingsLine(good: { title: string }[] | null, flags: { title: string }[] | null, locked: string | null): SumLine {
  const src = "Strengths and weaknesses";
  if (locked) return { k: "Strengths and flags", v: `Come with the ${locked} plan`, src };
  if (!good || !flags) return { k: "Strengths and flags", v: "Reading the findings…", src };
  if (!good.length && !flags.length) return { k: "Strengths and flags", v: "None found", src, why: "The checks found no strength and no red flag in the latest figures." };
  const three = good.slice(0, 3).map((g) => g.title);
  const st = three.length ? `Strengths: ${three.join("; ")}` : "No strength found";
  const fl = flags.length ? `Flags: ${flags[0].title}${flags.length > 1 ? ` (+${flags.length - 1} more)` : ""}` : "No red flag";
  return { k: "Strengths and flags", v: `${st} · ${fl}`, src };
}

const median = (xs: number[]) => { const a = [...xs].sort((x, y) => x - y), m = Math.floor(a.length / 2); return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2; };

/** Line 4: the company's P/E against the median P/E of its peers (the peers list's own figures). Fewer than two peer P/Es: no comparison, and why. */
export function valuationLine(pe: number | null | undefined, self: string, items: PeerItem[] | undefined, asOf: string | null | undefined): SumLine {
  const src = `Peers${dateOf(asOf) ? ` · ${dateOf(asOf)}` : ""}`;
  if (items === undefined) return { k: "Valuation against peers", v: "Reading the peers…", src };
  const peerPe = items.filter((p) => p.symbol !== self && p.pe != null && p.pe > 0).map((p) => p.pe as number);
  if (pe == null || pe <= 0) return { k: "Valuation against peers", v: "No comparison", src, why: pe == null ? "The company has no P/E on file." : "The P/E is not meaningful: the company made a loss." };
  if (peerPe.length < 2) return { k: "Valuation against peers", v: `P/E ${nf(pe, 1)}×`, src, why: "Fewer than two peers have a P/E, so there is no peer median to compare with." };
  const m = median(peerPe), rel = pe / m;
  const word = rel >= 1.15 ? "above" : rel <= 0.85 ? "below" : "close to";
  return { k: "Valuation against peers", v: `P/E ${nf(pe, 1)}×, ${word} the peer median of ${nf(m, 1)}× (${peerPe.length} peers)`, src };
}

const rowOf = (t: Financials["quarterly"]["pl"], k: string) => t.rows[k] ?? [];
const chg = (a: number | null | undefined, b: number | null | undefined) => (a == null || b == null || b === 0 ? null : ((a - b) / Math.abs(b)) * 100);

/** Line 5: the latest quarter's sales and net profit against the same quarter a year earlier (the quarterly profit and loss). */
export function quarterLine(f: Financials | undefined): SumLine {
  if (f === undefined) return { k: "Latest quarter", v: "Reading the results…", src: "Quarterly results" };
  const q = f.quarterly?.pl;
  if (!q || !q.periods.length) return { k: "Latest quarter", v: "Not shown", src: "Quarterly results", why: "No quarterly results are on file for this company." };
  const n = q.periods.length, last = n - 1, yoy = n >= 5 ? n - 5 : -1, label = q.periods[last];
  const end = dateOf(q.periodEnds?.[last]);
  const src = `Quarterly results${end ? ` · quarter ended ${end}` : ` · ${label}`}`;
  if (yoy < 0) return { k: "Latest quarter", v: label, src, why: "Fewer than five quarters are on file, so there is no same quarter a year earlier to compare with." };
  const rv = chg(rowOf(q, "revenue")[last], rowOf(q, "revenue")[yoy]), np = chg(rowOf(q, "net_profit")[last], rowOf(q, "net_profit")[yoy]);
  if (rv == null && np == null) return { k: "Latest quarter", v: label, src, why: "Sales and net profit are not reported for both quarters." };
  const parts = [rv != null ? `sales ${pct(rv)}` : null, np != null ? `net profit ${pct(np)}` : null].filter(Boolean).join(", ");
  return { k: "Latest quarter", v: `${label}: ${parts} against a year earlier`, src };
}
