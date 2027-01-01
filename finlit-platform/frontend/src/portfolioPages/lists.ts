// Task #929: the member's stored holdings (Equity in the account's state, ETFs in their book, funds in their lines) as the list the portfolio pages show, and
// as the stored rows a save starts from (save.ts). Pure.
import type { EtfBook } from "./etfs";
import type { EtfPortfolio } from "../lib/etfPortfolio";
import type { MfPortfolio } from "../lib/mfPortfolio";
import { DEFAULT_PF, type Holding, type PState } from "../lib/portfolio";
import { accountsOf, bookOf, FIRST_ACCOUNT, type Account, type Held, type Sale } from "./books";
import type { Stored } from "./save";
import { toRow } from "../lib/etfBook";

const none: Held = { q: null, b: null, dt: "", ac: "" };

export type EqList = { eq: (Held & { s: string })[]; sx: Sale[]; acc: Account[]; odd: number; stored: { eq: PState; eqShown: Set<string> } };
export function equityList(state: PState, nameOf: (s: string) => string): EqList {
  const b = bookOf(state.holdings, "eq", nameOf);
  return { eq: [...b.held].map(([s, h]) => ({ ...h, s })), sx: b.sales, acc: accountsOf(state.portfolios, FIRST_ACCOUNT), odd: b.odd, stored: { eq: state, eqShown: b.shown } };
}

/** An index fund of Indian shares is an equity fund; one of bonds is not. */
const SHARES_INDEX = /index|nifty|sensex|etf/i, BONDS = /gilt|sdl|bond|debt|crisil|liquid|g-sec|gold|silver/i;
/** Equity, Hybrid, Debt or Other, from AMFI's own category ("Equity Scheme - Large Cap Fund"). */
export function fundType(category: string | null | undefined, name: string | null | undefined): string {
  const c = category ?? "", m = /^(Equity|Debt|Hybrid|Solution Oriented|Other)\b/i.exec(c), t = m ? m[1][0].toUpperCase() + m[1].slice(1).toLowerCase() : "Other";
  return t === "Other" && SHARES_INDEX.test(`${c} ${name ?? ""}`) && !BONDS.test(`${c} ${name ?? ""}`) ? "Equity" : t === "Solution oriented" ? "Solution" : t;
}
export const fundMonths = (category: string | null | undefined, name: string | null | undefined) => (fundType(category, name) === "Equity" ? 12 : 24);

export type MfList = { held: Map<string, Held>; sx: Sale[]; odd: number; stored: Stored["mf"] };
export function fundList(p: MfPortfolio, first: string, nameOf: (id: string) => string): MfList {
  const all = [...p.holdings.map((h) => ({ id: h.id, code: h.code, folio: h.folio, lines: h.lines ?? [], cat: h.category, name: h.name })), ...(p.sold ?? []).map((h) => ({ id: h.id, code: h.code, folio: h.folio, lines: h.lines, cat: null, name: h.name }))];
  const by = new Map(all.map((h) => [h.id, h])), amounts: Stored["mf"]["amounts"] = new Map();
  const rows: Holding[] = all.flatMap((h) => h.lines.map((l): Holding => {
    amounts.set(l.id, { units: l.units, invested: l.invested });
    return { id: l.id, symbol: h.id, qty: l.units, price: l.invested != null && l.units > 0 ? Math.round((l.invested / l.units) * 10000) / 10000 : 0, ...(l.boughtOn ? { date: l.boughtOn } : {}), owned: true, pf: l.pf, ...(l.side === "sell" ? { side: "sell" as const } : {}) };
  }));
  const b = bookOf(rows, "mf", nameOf, (id) => fundMonths(by.get(id)?.cat, by.get(id)?.name)), held = new Map(p.holdings.map((h) => [h.id, b.held.get(h.id) ?? { ...none, ac: first }]));
  return { held, sx: b.sales, odd: b.odd, stored: { rows, shown: b.shown, first, funds: new Map(all.map((h) => [h.id, { code: h.code, folio: h.folio }])), amounts } };
}

export type EtfList = { held: Map<string, Held>; sx: Sale[]; odd: number; stored: Stored["etf"] };
export function etfList(p: EtfPortfolio, book: EtfBook, nameOf: (s: string) => string): EtfList {
  const rows = book.lots.map(toRow), b = bookOf(rows, "etf", nameOf), first = book.portfolios[0]?.id ?? DEFAULT_PF, on = [...new Set([...p.items.map((i) => i.symbol), ...book.names])];
  const sold = new Set(b.sales.map((s) => s.s)), listed = on.filter((s) => b.held.has(s) || !sold.has(s));
  return { held: new Map(listed.map((s) => [s, b.held.get(s) ?? { ...none, ac: first }])), sx: b.sales, odd: b.odd, stored: { rows, pfs: book.portfolios, shown: b.shown, on: new Set(on) } };
}
/** The stored lists of a page that does not show them all: a kind that is not on the page is empty and is never saved. */
export const storedOf = (eq?: EqList, mf?: MfList, etf?: EtfList): Stored => ({
  eq: eq?.stored.eq ?? { holdings: [] }, eqShown: eq?.stored.eqShown ?? new Set(), etf: etf?.stored ?? { rows: [], pfs: [], shown: new Set(), on: new Set() },
  mf: mf?.stored ?? { rows: [], shown: new Set(), first: DEFAULT_PF, funds: new Map(), amounts: new Map() },
  missing: { eq: !eq, mf: !mf, etf: !etf },
});
