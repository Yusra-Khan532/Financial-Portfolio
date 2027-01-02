// Task #929: what the pages ask the site for when the member adds holdings: reading a chosen file, finding which company, ETF or fund a line names, and the
// search box. The site's own readers and matchers do the work (lib/holdingsFile, holdingsPdf, mfCas, holdingsMatch, isin; the ETF and fund import previews).
// A file and its password never leave the device; only the ISINs and names in it are looked up.
import { apiGet, apiSend, rowsWithBseIds, type SearchIndex, type SearchRow } from "../lib/api";
import { capBucket } from "../lib/capBuckets";
import type { EtfItem } from "../lib/etf";
import type { Preview as EtfPreview } from "../lib/etfPortfolio";
import { gridsFromFile, type Grid } from "../lib/holdingsFile";
import { matchEntries } from "../lib/holdingsMatch";
import { isPdf, PdfPasswordError, readPdfHoldings, readPdfItems, gridFromPdfItems } from "../lib/holdingsPdf";
import { isinIn, resolveIsins } from "../lib/isin";
import { searchFunds, type Fund, type Preview as MfPreview } from "../lib/mfPortfolio";
import type { Statement } from "../lib/mfStatement";
import { cname } from "../lib/screener659p7";
import type { Kind } from "./books";
import { fundType } from "./lists";

/** A company, ETF or fund the member may add. `s` is a share's symbol; `id` an ETF's symbol or a fund's code. */
export type Info = { s?: string; id?: string; code?: number; n: string; p: number | null; ind?: string; size?: string; cat?: string; type?: string; plan?: string; tr?: string };
export type Match = { k: Kind; near: boolean; x: Info } | null;
export type Read = { sheets: Grid[]; t?: undefined } | { t: "lock"; wrong: boolean } | { t: "pdf" | "xls" | "broken" };
export type Known = { index: SearchIndex | undefined; priceOf: (symbol: string) => { price: number | null; cap: number | null } | undefined;
  /** reads the prices of these companies, so priceOf knows them */ look?: (symbols: string[]) => Promise<void> };

const HEAD = ["Name", "ISIN", "Quantity", "Average buy price", "LTP"];
const s = (v: number | string | null | undefined) => (v == null ? "" : String(v));

/** A fund statement as the columns the page's check reads. A folio without a column in the file has none here. */
export function gridOfStatement(st: Statement): Grid {
  const cols = ([["name", "Scheme"], ["isin", "ISIN"], ["folio", "Folio"], ["units", "Units"], ["avgCost", "Average NAV"], ["invested", "Invested amount"], ["nav", "NAV"], ["current", "Current value"]] as const).filter(([k]) => st.rows.some((r) => r[k]));
  return [cols.map((c) => c[1]), ...st.rows.map((r) => cols.map(([k]) => s(r[k])))];
}

/** The chosen file as rows, or why it cannot be read. */
export async function readFile(file: File, kind: Kind, index: SearchIndex | undefined, password?: string): Promise<Read> {
  const head = new Uint8Array(await file.slice(0, 8).arrayBuffer());
  if (!isPdf(file, head)) {
    try { return { sheets: await gridsFromFile(file) }; } catch { return { t: head[0] === 0xd0 ? "xls" : "broken" }; }
  }
  try {
    if (kind === "mf") {
      const { statementFromPdf } = await import("../lib/mfCas");
      return { sheets: [gridOfStatement(await statementFromPdf(file, password))] };
    }
    const f = await readPdfHoldings(file, index ? rowsWithBseIds(index) : [], password, index);
    const rows = [...f.found.map((x) => [x.isin ? x.name : x.input, s(x.isin), s(x.qty), s(x.avg), s(x.rate)]), ...(f.funds ?? []).map((x) => [x.input, x.isin, s(x.qty), "", s(x.rate)])];
    if (!rows.length) return { sheets: [gridFromPdfItems(await readPdfItems(file, password))] };
    const on = HEAD.map((_, i) => i < 2 || rows.some((r) => r[i]));
    return { sheets: [[HEAD, ...rows].map((r) => r.filter((_, i) => on[i]))] };
  } catch (e) {
    if (e instanceof PdfPasswordError) return { t: "lock", wrong: e.wrong };
    return { t: "pdf" };
  }
}

/** The prices of these companies, if they come in time: a name without a price is still the right company, so a busy server never holds the list back. */
const LOOK_MS = 6_000;
const look = async (k: Known, symbols: string[]) => {
  if (!k.look || !symbols.length) return;
  await Promise.race([k.look([...new Set(symbols)]).catch(() => undefined), new Promise((z) => setTimeout(z, LOOK_MS))]);
};
export const shareInfo = (k: Known, symbol: string, name: string): Info => {
  const i = k.index?.rows.findIndex((r) => r[0] === symbol) ?? -1, q = k.priceOf(symbol), ind = i >= 0 ? k.index?.industries?.[k.index.ind?.[i] ?? -1] : undefined;
  return { s: symbol, n: cname(name), p: q?.price ?? null, ind: ind ?? "", size: capBucket(q?.cap ?? (i >= 0 ? k.index?.mc?.[i] || null : null))?.short ?? "" };
};
const fundInfo = (f: Fund): Info => ({ id: String(f.code), code: f.code, n: cname(f.name.split(" - ")[0]) + ([f.plan, f.option].filter((v) => v && v !== "Growth").length ? ` · ${[f.plan, f.option].filter((v) => v && v !== "Growth").join(" · ")}` : ""), p: null, plan: f.plan, cat: f.plan ? `${f.plan} plan` : "", type: fundType(null, f.name) });

/** Which company, ETF or fund each [ISIN, name] is, in order; null where none is. The page's own kind is tried first, then the others, so a file of the
 *  wrong kind says what it holds. A line without an ISIN that is only close to a name comes back as `near`, for the member to check. */
export async function matchLines(lines: [string, string][], kind: Kind, k: Known): Promise<Match[]> {
  const out: Match[] = lines.map(() => null), open = () => lines.flatMap((_, i) => (out[i] ? [] : [i]));
  const ask = lines.map(([isin, name]) => ({ isin: isin || isinIn(name) || "", name: isinIn(name) === name.trim().toUpperCase() ? "" : name }));
  const shares = async () => {
    const at = open().filter((i) => !ask[i].isin.startsWith("INF")); if (!at.length || !k.index) return;
    const index: SearchRow[] = rowsWithBseIds(k.index), isins = at.flatMap((i) => (ask[i].isin ? [ask[i].isin] : [])), res = isins.length ? await resolveIsins(isins, k.index) : null;
    const hits: [number, { symbol: string; name: string }, boolean][] = [];
    for (const i of at) {
      const m = matchEntries([{ ...(ask[i].isin ? { isin: ask[i].isin } : {}), name: ask[i].name || ask[i].isin }], index, res?.answers ?? null, true), hit = m.found[0] ?? m.check[0];
      // an old name of a company, or a name that only starts the same way, waits for the member's look
      if (hit) hits.push([i, hit, !m.found.length && hit.how !== "exact"]);
    }
    await look(k, hits.map(([, h]) => h.symbol));
    for (const [i, h, near] of hits) out[i] = { k: "eq", near, x: shareInfo(k, h.symbol, h.name) };
  };
  const etfs = async () => {
    const at = open().filter((i) => !ask[i].isin.startsWith("INE")); if (!at.length) return;
    const r = await apiSend<EtfPreview>("POST", "/api/me/etf-portfolio/import-preview", { rows: at.map((i, n) => ({ row: n + 1, isin: ask[i].isin || undefined, symbol: ask[i].name.slice(0, 60) || undefined, name: ask[i].name.slice(0, 120) || undefined })) });
    r.rows.forEach((x) => { if (x.etf) out[at[x.i]] = { k: "etf", near: false, x: { id: x.etf.symbol, n: x.etf.name, p: null, tr: x.etf.fundHouse ?? "" } }; });
  };
  const funds = async () => {
    const at = open().filter((i) => (ask[i].isin ? ask[i].isin.startsWith("INF") : kind === "mf" || /\b(fund|plan|growth|idcw)\b/i.test(ask[i].name))); if (!at.length) return;
    // the preview reads whole statement lines: each is sent with its own number of units, so two names of one fund are not taken for a repeated line
    const r = await apiSend<MfPreview>("POST", "/api/me/mf-portfolio/import-preview", { rows: at.map((i, n) => ({ row: n + 1, isin: ask[i].isin || undefined, name: ask[i].name.slice(0, 200) || undefined, units: String(n + 1) })) });
    r.rows.forEach((x) => { const f = x.fund ?? x.suggested; if (f) out[at[x.i]] = { k: "mf", near: !x.fund, x: fundInfo(f) }; });
  };
  const order = kind === "mf" ? [funds, etfs, shares] : kind === "etf" ? [etfs, shares, funds] : [shares, etfs, funds];
  let first: unknown = null;
  for (const [n, f] of order.entries()) { try { await f(); } catch (e) { if (!n) first = e; } }     // another kind that cannot be asked just now leaves those lines unmatched
  if (first && !out.some(Boolean)) throw first;
  return out;
}

const words = (t: string) => t.toLowerCase().replace(/[^a-z0-9& ]+/g, " ").trim();
/** Companies by name, symbol, BSE code or ISIN, from the company list already in the page. */
export function findShares(q: string, k: Known, n = 8): Info[] {
  const t = words(q), T = q.trim().toUpperCase(), I = k.index; if (!t || !I) return [];
  const old = new Set(Object.keys(I.was ?? {})), hits: [number, number][] = [];
  I.rows.forEach((r, i) => {
    if (old.has(r[0])) return;
    const nm = words(r[1]), sym = r[0].toUpperCase();
    const at = sym === T || r[2] === T || r[4]?.toUpperCase() === T || I.isin?.[i] === T ? 0 : nm.startsWith(t) ? 1 : sym.startsWith(T) ? 2 : (" " + nm).includes(" " + t) ? 3 : -1;
    if (at >= 0) hits.push([at, i]);
  });
  return hits.sort((a, b) => a[0] - b[0] || (I.mc?.[b[1]] ?? 0) - (I.mc?.[a[1]] ?? 0)).slice(0, n).map(([, i]) => shareInfo(k, I.rows[i][0], I.rows[i][1]));
}
export async function search(q: string, kind: Kind, k: Known): Promise<Info[]> {
  if (kind === "eq") { const L = findShares(q, k); await look(k, L.map((x) => x.s!)); return L.map((x) => shareInfo(k, x.s!, x.n)); }
  if (kind === "etf") return (await apiGet<{ items: EtfItem[] }>(`/api/etf?q=${encodeURIComponent(q)}&limit=8`)).items.map((e) => ({ id: e.symbol, n: e.name, p: e.price, tr: e.categoryLabel ?? "" }));
  return (await searchFunds(q)).map(fundInfo);
}
