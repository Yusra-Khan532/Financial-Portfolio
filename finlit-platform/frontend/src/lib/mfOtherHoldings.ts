// Task #635 (team, 10 Dec 2026): "The other N holdings" of the mutual fund report (section 06), drawn as the team's "FinLit holdings list redesign"
// PDF: one panel with a bar of each type's share and a button per type, Indian shares in cards by sector, shares listed abroad / REITs, InvITs & fund
// units / cash in three cards, and debt as a table of issuers with each paper's maturity date (dates already past are struck through).
// Everything here is worked out from the fund house's disclosure lines (holdingsModel's rows), never typed. It describes; it never advises.
import type { HRow, Kind } from "./mfReport";
import { KINDS } from "./mfReport";

/** The PDF's names of the five types ("&" where the report's other parts write "and"). */
export const OH_KIND_NAME: Record<Kind, string> = { india: "Indian shares", abroad: "Shares listed abroad", other: "REITs, InvITs & fund units", debt: "Debt", cash: "Cash & receivables" };

const sum = (xs: number[]) => xs.reduce((a, b) => a + b, 0);
const r2 = (v: number) => Math.round(v * 100) / 100;

// ------------------------------------------------------------------------------------------------ Indian shares by sector

/** NSE's sector of a share (its 22 sectors, docs: lib/nseTaxonomy) in the PDF's plain group names. */
const SECTOR_GROUP: Record<string, string> = {
  "financial services": "Banks & finance",
  healthcare: "Pharma & healthcare",
  "automobile and auto components": "Auto & components",
  "oil gas & consumable fuels": "Energy, oil & gas",
  power: "Power & utilities", utilities: "Power & utilities",
  "fast moving consumer goods": "Consumer", "consumer durables": "Consumer", "consumer services": "Consumer", textiles: "Consumer",
  "information technology": "IT & services", services: "IT & services",
  "metals & mining": "Metals",
  "capital goods": "Industrials & defence", construction: "Industrials & defence",
  telecommunication: "Telecom",
  "media entertainment & publication": "Media",
  "construction materials": "Materials & chemicals", chemicals: "Materials & chemicals", "forest materials": "Materials & chemicals",
  realty: "Realty",
  diversified: "Diversified",
};
export const NO_SECTOR = "Sector not given";
/** The card a share of an Indian company sits in. A share the disclosure gives no NSE sector for sits in "Sector not given", never a guess. */
export function sectorGroup(sector: string | null | undefined): string {
  const k = String(sector ?? "").toLowerCase().replace(/,/g, "").replace(/\s+/g, " ").trim();
  return SECTOR_GROUP[k] ?? (k ? "Other sectors" : NO_SECTOR);
}

// ------------------------------------------------------------------------------------------------ debt papers

const MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
/** "2 Dec 26" for 2026-12-02 (the PDF's date chips). */
export const shortDate = (iso: string) => { const [y, m, d] = iso.split("-").map(Number); return `${d} ${MON[m - 1]} ${String(y).slice(2)}`; };
/** "2 Dec 2026". */
export const longDate = (iso: string) => { const [y, m, d] = iso.split("-").map(Number); return `${d} ${MON[m - 1]} ${y}`; };

/** What a debt paper is, from its ISIN: India's ISIN gives the kind of security in characters 8 and 9 (16 a certificate of deposit, 14 commercial
 *  paper, 07 / 08 debentures and bonds; a "D" in place of the 1 or 0 once a series runs out), IN00 + year + X / Y / Z a treasury bill, IN00 + digits a
 *  government bond. The name is read only when there is no ISIN. */
export function debtKind(isin: string | null | undefined, raw: string): string {
  const s = String(isin ?? "").toUpperCase();
  if (/^IN00\d{4}[XYZ]/.test(s) || /\bt-?bill\b|treasury bill/i.test(raw)) return "Treasury bill";
  if (/^IN00\d/.test(s)) return "Government bond";
  if (/^IN[1-3]\d/.test(s)) return "State government bond";
  if (/^IN[EF]/.test(s) && s.length === 12) {
    const c = s.slice(7, 9), code = c[0] === "D" ? "1" + c[1] : c;
    if (code === "16") return "Bank CD";
    if (code === "14") return "Commercial paper";
    if (code === "07" || code === "08" || /^D[78]$/.test(c)) return "Bond or debenture";
  }
  if (/\bCD\b|certificate of deposit/i.test(raw)) return "Bank CD";
  if (/\bCP\b|commercial paper/i.test(raw)) return "Commercial paper";
  return "Debt paper";
}
const ISSUER_SHORT: Record<string, string> = { "national bank for agriculture and rural development": "NABARD" };
/** The issuer and maturity date of a debt line as the fund house writes it: "Punjab National Bank (02/12/2026)", "364 Days Tbill (MD 15/01/2027)".
 *  The maturity is null when the line carries no date (the page then says so). */
export function debtPaper(raw: string, isin: string | null | undefined, name: string): { issuer: string; kind: string; maturity: string | null } {
  const kind = debtKind(isin, raw);
  const m = /\(\s*(?:MD\s*)?(\d{1,2})\/(\d{1,2})\/(\d{4})\s*\)\s*$/i.exec(raw) || /(?:MD\s*)?(\d{1,2})\/(\d{1,2})\/(\d{4})\s*$/i.exec(raw);
  const maturity = m ? `${m[3]}-${m[2].padStart(2, "0")}-${m[1].padStart(2, "0")}` : null;
  let issuer = kind === "Treasury bill" ? "Government T-bills" : name.replace(/\s*\(\s*(?:MD\s*)?\d{1,2}\/\d{1,2}\/\d{4}\s*\)\s*$/i, "").trim();
  issuer = ISSUER_SHORT[issuer.toLowerCase()] ?? issuer;
  return { issuer: issuer || name, kind, maturity };
}

// ------------------------------------------------------------------------------------------------ the model

export type OhPaper = { row: HRow; maturity: string | null; matured: boolean };
export type OhIssuer = { issuer: string; kind: string; pct: number; papers: OhPaper[] };
export type OhSector = { name: string; pct: number; rows: HRow[] };
export type OtherHoldings = {
  n: number; pct: number;
  kinds: { kind: Kind; n: number; pct: number }[];
  india: OhSector[]; abroad: HRow[]; other: HRow[]; cash: HRow[];
  debt: { papers: number; issuers: number; matured: number; rows: OhIssuer[] };
};
const bySize = (a: HRow, b: HRow) => b.pct - a.pct || a.name.localeCompare(b.name);

/** The holdings after the 10 largest, grouped as the PDF draws them. Largest first inside every group; sector cards by how many shares they hold
 *  (then by share of the fund); issuers by how many papers (then by share). `today` (yyyy-mm-dd, India's date) marks the papers already matured. */
export function otherHoldings(rest: HRow[], today: string): OtherHoldings {
  const of = (k: Kind) => rest.filter((r) => r.kind === k).sort(bySize);
  const kinds = KINDS.map((kind) => { const a = rest.filter((r) => r.kind === kind); return { kind, n: a.length, pct: r2(sum(a.map((r) => r.pct))) }; }).filter((k) => k.n > 0);
  const sec = new Map<string, HRow[]>();
  for (const r of of("india")) { const g = sectorGroup(r.sector); sec.set(g, [...(sec.get(g) || []), r]); }
  const india = [...sec.entries()].map(([name, rows]) => ({ name, rows, pct: r2(sum(rows.map((r) => r.pct))) }))
    .sort((a, b) => (a.name === NO_SECTOR ? 1 : 0) - (b.name === NO_SECTOR ? 1 : 0) || b.rows.length - a.rows.length || b.pct - a.pct || a.name.localeCompare(b.name));
  const iss = new Map<string, OhIssuer>();
  for (const r of of("debt")) {
    const p = debtPaper(r.raw, r.isin, r.name), key = p.issuer + "\u0000" + p.kind;
    const cur = iss.get(key) || { issuer: p.issuer, kind: p.kind, pct: 0, papers: [] };
    cur.papers.push({ row: r, maturity: p.maturity, matured: p.maturity != null && p.maturity < today });
    cur.pct = r2(cur.pct + r.pct);
    iss.set(key, cur);
  }
  const rows = [...iss.values()].sort((a, b) => b.papers.length - a.papers.length || b.pct - a.pct || a.issuer.localeCompare(b.issuer));
  for (const x of rows) x.papers.sort((a, b) => (a.maturity ?? "9999") .localeCompare(b.maturity ?? "9999") || b.row.pct - a.row.pct);
  const papers = rows.flatMap((x) => x.papers);
  return {
    n: rest.length, pct: r2(sum(rest.map((r) => r.pct))), kinds, india, abroad: of("abroad"), other: of("other"), cash: of("cash"),
    debt: { papers: papers.length, issuers: new Set(rows.map((x) => x.issuer)).size, matured: papers.filter((p) => p.matured).length, rows },
  };
}

/** Does a holding's name (as shown or as published) contain the words typed? Case and extra spaces do not count. */
export function nameMatches(r: HRow, q: string, also = ""): boolean {
  const t = q.trim().toLowerCase().replace(/\s+/g, " ");
  if (!t) return true;
  return [r.name, r.raw, also].some((s) => s.toLowerCase().replace(/\s+/g, " ").includes(t));
}

/** Today's date in India (yyyy-mm-dd), the day the "already matured" marks are read against. */
export function todayIndia(now = new Date()): string {
  try { return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata", year: "numeric", month: "2-digit", day: "2-digit" }).format(now); }
  catch { return now.toISOString().slice(0, 10); }
}
