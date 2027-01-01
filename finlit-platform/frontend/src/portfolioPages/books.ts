// Task #929: the member's own list, as the four portfolio pages show it, and back again.
//   listOf   the stored buys and sales (Equity in the account's state, ETFs in their book, funds in their lines) -> what is still held of each buy, and
//            every sale with the buys it used, first in, first out (lib/ledger.ts, the same walk as the server's)
//   rowsBack a change made on the page -> the stored rows: only the holdings that changed are rebuilt; every stored row the page does not show (a sale
//            larger than what was held, a draft) stays as it is, and ids, notes, ISINs and a statement's rate mark are kept
// Pure sums, no React, no requests. Describes; never advice.
import { ledgerOf, pfOf, pfsOf } from "../lib/ledger";
import { DEFAULT_PF, type Holding, type Portfolio } from "../lib/portfolio";

export type Kind = "eq" | "mf" | "etf";
export type Lot = { q: number; b: number | null; dt: string; lid?: string; ac?: string };
/** A holding as the page keeps it: `buys` only when more than one buy is left; `lid` the stored row of a single buy. */
export type Held = { q: number | null; b: number | null; dt: string; ac: string; lid?: string; buys?: Lot[] };
/** One buy used by one sale. Several with the same `id` are one sale. `m`: the months after which a gain is long-term. */
export type Sale = { k: Kind; s: string; n: string; ac: string; q: number; b: number | null; dt: string; sd: string; p: number; m: number; id: string; lid?: string; f?: 1 };
export type Account = { id: string; n: string };

const r4 = (n: number) => +n.toFixed(4);
const paid = (n: number | undefined) => (n != null && n > 0 ? n : null);

/** The average price of the buys that have one; null when none has. */
export function average(lots: { q: number; b: number | null }[]): number | null {
  const p = lots.filter((l) => l.q && l.b), q = p.reduce((a, l) => a + l.q, 0);
  if (q && p.every((l) => l.b === p[0].b)) return p[0].b;      // one price stays exactly that price: 12 x 213.31 / 12 is 213.31000000000003
  return q ? p.reduce((a, l) => a + l.q * (l.b as number), 0) / q : null;
}

/** One key's stored rows (every account) -> what is held, the sales, and the stored rows those two stand for. */
export function openOf(rows: Holding[], key: string, kind: Kind, name: string, months: number): { held: Held | null; sales: Sale[]; shown: Set<string>; odd: number } {
  const lots: Lot[] = [], sales: Sale[] = [], shown = new Set<string>(); let odd = 0, named = false, first = "";
  for (const pf of pfsOf(rows, key)) {
    const l = ledgerOf(rows, key, pf);
    first ||= pf;
    for (const b of l.buys) {
      shown.add(b.row.id);
      if (b.left > 0) lots.push({ q: r4(b.left), b: paid(b.row.price), dt: b.row.date ?? "", lid: b.row.id, ac: pf });
    }
    for (const s of l.sales) {
      if (s.err != null || !s.row.date || !(s.row.price > 0)) { odd++; continue; }      // larger than what was held, or without its date or price: not counted, kept as stored
      shown.add(s.row.id);
      for (const f of s.from) {
        const b = l.buys.find((x) => x.row.id === f.id)!;
        sales.push({ k: kind, s: key, n: name, ac: pf, q: r4(f.qty), b: paid(b.row.price), dt: f.date ?? "", sd: s.row.date, p: s.row.price, m: months, id: s.row.id, lid: f.id });
      }
    }
    if (!l.buys.length && !l.sales.length) named = true;
  }
  if (!lots.length) return { held: named ? { q: null, b: null, dt: "", ac: first } : null, sales, shown, odd };
  lots.sort((a, b) => (a.dt || "9").localeCompare(b.dt || "9"));
  const ac = lots[0].ac as string, own = lots.map((l) => { const { ac: a, ...x } = l; return a === ac ? x : l; });
  const held: Held = { q: r4(lots.reduce((a, l) => a + l.q, 0)), b: average(lots), dt: lots[0].dt, ac };
  if (own.length > 1) held.buys = own; else held.lid = lots[0].lid;
  return { held, sales, shown, odd };
}

/** Every key of a list in its stored order (the first time each is seen). */
export const keysOf = (rows: Holding[]) => [...new Set(rows.map((h) => h.symbol))];

export type Book = { held: Map<string, Held>; sales: Sale[]; shown: Set<string>; /** sales that are not counted */ odd: number };
export function bookOf(rows: Holding[], kind: Kind, nameOf: (k: string) => string, monthsOf: (k: string) => number = () => 12): Book {
  const out: Book = { held: new Map(), sales: [], shown: new Set(), odd: 0 };
  for (const k of keysOf(rows)) {
    const o = openOf(rows, k, kind, nameOf(k), monthsOf(k));
    if (o.held) out.held.set(k, o.held);
    out.sales.push(...o.sales); o.shown.forEach((x) => out.shown.add(x)); out.odd += o.odd;
  }
  return out;
}

/** What the one account everything belongs to is called until the member names it. */
export const FIRST_ACCOUNT = "My portfolio";
/** The accounts of a list for the page: its own, or the one unnamed account everything belongs to. */
export const accountsOf = (pfs: Portfolio[] | undefined, name: string): Account[] => (pfs?.length ? pfs.map((p) => ({ id: p.id, n: p.name })) : [{ id: DEFAULT_PF, n: name }]);

const lotsOf = (h: Held): Lot[] => (h.buys ?? [{ q: h.q ?? 0, b: h.b, dt: h.dt, ...(h.lid ? { lid: h.lid } : {}) }]).filter((l) => l.q > 0);
let n = 0;
/** A new row's id, as the server takes it (a-z and 0-9, at most 16). */
export const rowId = () => (Date.now().toString(36) + (n++ % 1296).toString(36).padStart(2, "0") + Math.random().toString(36).slice(2, 5)).slice(-16);

const same = (a: number | null, b: number | null) => (a == null || b == null ? a == b : Math.abs(a - b) < 0.00005);
const withPf = (h: Holding, pf: string, bare: boolean): Holding => { const x = { ...h }; if (bare && pf === DEFAULT_PF) delete x.pf; else x.pf = pf; return x; };

/** What one key's rows become after a change. `rows`: its stored rows now; `seen`: every stored row met so far, by id (so an undo gives back the same rows).
 *  `bare`: rows of the first account carry no account id (Equity). Null `held` and no sales: the holding was removed. */
export function keyRows(key: string, rows: Holding[], shown: Set<string>, held: Held | null, sales: Sale[], seen: Map<string, Holding>, bare: boolean, isin?: string | null): Holding[] {
  if (!held && !sales.length) return [];
  const home = held?.ac || sales[0]?.ac || (rows[0] ? pfOf(rows[0]) : DEFAULT_PF);
  const base = (id: string | undefined): Holding => { const o = id ? seen.get(id) : undefined; return o ? { ...o } : { id: rowId(), symbol: key, qty: 0, price: 0, ...(isin ? { isin } : {}) }; };
  const buy = (from: string | undefined, qty: number, b: number | null, dt: string, pf: string): Holding => {
    const h: Holding = { ...base(from), symbol: key, qty: r4(qty), owned: true }; delete h.side;
    if (!same(paid(h.price), b)) { h.price = b ?? 0; delete h.priceFrom; delete h.priceOn; }
    if (dt) h.date = dt; else delete h.date;
    return withPf(h, pf, bare);
  };
  // what each stored buy gave to the sales that are listed
  const used = new Map<string, { q: number; b: number | null; dt: string; ac: string }>(), loose = new Map<string, { q: number; b: number | null; dt: string; ac: string }>();
  for (const s of sales) {
    const m = s.lid ? used : loose, k = s.lid ?? [s.id, s.b, s.dt, s.ac].join("|"), u = m.get(k);
    if (u) { u.q += s.q; u.b ??= s.b; u.dt ||= s.dt; } else m.set(k, { q: s.q, b: s.b, dt: s.dt, ac: s.ac || home });
  }
  const buys: Holding[] = [], open = held?.q ? lotsOf(held) : [];
  for (const l of open) {
    const u = l.lid ? used.get(l.lid) : undefined;
    if (l.lid) used.delete(l.lid);
    const id = l.lid && !buys.some((x) => x.id === l.lid) ? l.lid : undefined;
    buys.push(buy(id, l.q + (u?.q ?? 0), l.b ?? u?.b ?? null, l.dt || u?.dt || "", l.ac || held!.ac || home));
  }
  used.forEach((u, lid) => buys.push(buy(lid, u.q, u.b, u.dt, u.ac)));
  loose.forEach((u) => buys.push(buy(undefined, u.q, u.b, u.dt, u.ac)));
  const sold: Holding[] = [];
  for (const id of new Set(sales.map((s) => s.id))) {
    const x = sales.filter((s) => s.id === id), h: Holding = { ...(seen.get(id) ?? { ...base(undefined), id: /^[a-z0-9]{1,16}$/.test(id) ? id : rowId() }), symbol: key, qty: r4(x.reduce((a, s) => a + s.q, 0)), price: x[0].p, date: x[0].sd, owned: true, side: "sell" };
    sold.push(withPf(h, x[0].ac || home, bare));
  }
  const taken = new Set([...buys, ...sold].map(pfOf));
  const kept = rows.filter((r) => !shown.has(r.id) && (r.owned || !taken.has(pfOf(r))));       // rows the page does not show, and a name in another account
  const out = [...buys, ...sold, ...kept];
  if (!open.length && held && !out.some((r) => !r.owned)) {
    const nm = rows.find((r) => !r.owned);
    out.push(nm ?? withPf({ ...base(undefined), qty: 1, price: 0, owned: false }, held.ac || home, bare));
  }
  return out;
}

export type Keyed = { key: string; held: Held | null; sales: Sale[] };
/** The keys whose holding or sales differ between two lists. */
export function changedKeys(was: Keyed[], now: Keyed[]): Keyed[] {
  const txt = (k: Keyed | undefined) => (k ? JSON.stringify([k.held && { q: k.held.q, l: k.held.q ? lotsOf(k.held).map((l) => [l.q, l.b, l.dt, l.lid ?? "", l.ac || k.held!.ac]) : [], a: k.held.ac },
    k.sales.map((s) => [s.id, s.q, s.b, s.dt, s.sd, s.p, s.lid ?? "", s.ac])]) : "");
  const a = new Map(was.map((k) => [k.key, k])), b = new Map(now.map((k) => [k.key, k])), out: Keyed[] = [];
  for (const k of new Set([...b.keys(), ...a.keys()])) if (txt(a.get(k)) !== txt(b.get(k))) out.push(b.get(k) ?? { key: k, held: null, sales: [] });
  return out;
}

/** The whole list after a change: unchanged keys keep their rows and place, changed ones are rebuilt in place, new ones go last. */
export function rowsBack(rows: Holding[], shown: Set<string>, changed: Keyed[], seen: Map<string, Holding>, bare: boolean, isinOf: (k: string) => string | null | undefined = () => null): Holding[] {
  const next = new Map(changed.map((c) => [c.key, keyRows(c.key, rows.filter((r) => r.symbol === c.key), shown, c.held, c.sales, seen, bare, isinOf(c.key))]));
  const out: Holding[] = [], done = new Set<string>();
  for (const r of rows) {
    const x = next.get(r.symbol);
    if (!x) out.push(r); else if (!done.has(r.symbol)) { done.add(r.symbol); out.push(...x); }
  }
  for (const [k, x] of next) if (!done.has(k)) out.push(...x);
  return out;
}
