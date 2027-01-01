// Task #929: saving a change made on the four portfolio pages, through the calls the site already had: PUT /api/me/portfolio (Equity), PUT
// /api/me/etf-portfolio/book, and the fund routes (add, change, remove, import-commit, clear). The page changes its own list at once and hands over the list
// before and after; here the holdings that differ are worked out (books.ts) and only those are sent. Saves run one after another. When the site refuses, the
// promise is refused with the site's own words, and the page puts the last good list back.
import { apiSend } from "../lib/api";
import { savePortfolio } from "../lib/account";
import { toLots } from "../lib/etfBook";
import { pfOf, savable } from "../lib/ledger";
import { DEFAULT_PF, portfolio, type Holding, type Portfolio, type PState } from "../lib/portfolio";
import { changedKeys, FIRST_ACCOUNT, rowsBack, type Account, type Held, type Keyed, type Kind, type Sale } from "./books";

const MF = "/api/me/mf-portfolio", ETF = "/api/me/etf-portfolio";
export type PageList = { PF: { eq: (Held & { s: string })[]; mf: (Held & { id: string; code?: number; folio?: string })[]; etf: (Held & { id: string })[]; sx: Sale[] }; ACC: Account[] };
/** The stored lists a save starts from. `amounts`: the exact amount of each stored fund line (its NAV is worked out, so the amount is the truth). */
export type Stored = {
  /** lists that have not come from the server: nothing is saved onto one, since a save replaces what is stored */ missing?: Partial<Record<Kind, boolean>>;
  eq: PState; eqShown: Set<string>;
  etf: { rows: Holding[]; pfs: Portfolio[]; shown: Set<string>; /** on the list, with buys or by name only */ on: Set<string> };
  mf: { rows: Holding[]; shown: Set<string>; first: string; funds: Map<string, { code: number; folio: string }>; amounts: Map<string, { units: number; invested: number | null }> };
};
export type Deps = { isinOf: (symbol: string) => string | null | undefined; /** after every save, done or refused: read the changed lists again */ after: (kinds: Kind[], ok: boolean) => void };

/** The site's own sentence for a refused save. */
export function whyNot(e: unknown): string {
  const b = (e as { body?: { detail?: { detail?: unknown } | string } } | null)?.body?.detail;
  const t = typeof b === "string" ? b : b?.detail;
  return typeof t === "string" && t ? `${t} Your list is as it was.` : "That could not be saved. Your list is as it was.";
}

export function keyedOf(l: PageList, k: Kind): Keyed[] {
  const sx = l.PF.sx.filter((x) => x.k === k), held = new Map<string, Held>(k === "eq" ? l.PF.eq.map((h) => [h.s, h]) : l.PF[k].map((h) => [h.id, h]));
  return [...new Set([...held.keys(), ...sx.map((x) => x.s)])].map((key) => ({ key, held: held.get(key) ?? null, sales: sx.filter((x) => x.s === key) }));
}

const NAMED: Record<Kind, string> = { eq: "equity", mf: "MF", etf: "ETF" };
type Line = { units: string; invested?: string; avgCost?: string; boughtOn?: string; pf: string; side: "buy" | "sell" };

export function createSaver(first: Stored, deps: Deps) {
  let cur = first, queue: Promise<unknown> = Promise.resolve(), waiting = 0;
  const seen: Record<Kind, Map<string, Holding>> = { eq: new Map(), mf: new Map(), etf: new Map() };
  const amounts = new Map<string, { units: number; invested: number | null }>(), funds = new Map<string, { code: number; folio: string }>(), alias = new Map<string, string>();
  let cleared: { was: string } | null = null;
  /** Equity accounts met so far, and the rows that left with a removed one: an undo brings back both as they were. */
  const met = new Map<string, Portfolio>(), parked = new Map<string, Holding[]>();
  const learn = (s: Stored) => {
    s.eq.holdings.forEach((h) => seen.eq.set(h.id, h)); s.etf.rows.forEach((h) => seen.etf.set(h.id, h)); s.mf.rows.forEach((h) => seen.mf.set(h.id, h));
    s.mf.amounts.forEach((v, k) => amounts.set(k, v)); s.mf.funds.forEach((v, k) => funds.set(k, v));
  };
  learn(first);

  async function equity(ch: Keyed[], acc: Account[]) {
    const was = cur.eq.holdings, old = cur.eq.portfolios ?? [], named = acc.length > 1 || old.length > 0 || (acc.length === 1 && acc[0].n !== FIRST_ACCOUNT);
    old.forEach((p) => met.set(p.id, p));
    const pfs: Portfolio[] = named ? acc.map((a) => { const p = met.get(a.id); return p ? { ...p, name: a.n } : { id: a.id, name: a.n, created: new Date().toISOString().slice(0, 10) }; }) : [];
    const all = rowsBack(cur.eq.holdings, cur.eqShown, ch, seen.eq, true, deps.isinOf), gone = new Set(old.map((p) => p.id).filter((id) => !acc.some((a) => a.id === id)));
    // rows the page does not show: another account's own row of a share that left with this one stays; an undo gives an account its rows back
    const unseen = gone.size ? cur.eq.holdings.filter((h) => !cur.eqShown.has(h.id) && !gone.has(pfOf(h))) : [];
    const back = [...unseen, ...acc.flatMap((a) => parked.get(a.id) ?? [])].filter((h) => !all.some((x) => x.id === h.id)), holdings = [...all.filter((h) => !gone.has(pfOf(h))), ...back];
    const state: PState = { holdings, ...(pfs.length ? { portfolios: pfs } : {}) };
    await savePortfolio(savable(holdings), pfs);
    portfolio.replace(state);
    holdings.forEach((h) => seen.eq.set(h.id, h));
    gone.forEach((id) => parked.set(id, was.filter((h) => pfOf(h) === id))); acc.forEach((a) => parked.delete(a.id));
    cur = { ...cur, eq: state, eqShown: shownAfter(cur.eqShown, cur.eq.holdings, holdings) };
    back.forEach((h) => cur.eqShown.delete(h.id));                              // still rows the page does not show
  }

  async function etfs(ch: Keyed[]) {
    const { rows, pfs, on, shown } = cur.etf, next = rowsBack(rows, shown, ch, seen.etf, false), left = new Set(on);
    const gone = ch.filter((c) => !c.held && !c.sales.length).map((c) => c.key);
    if (gone.length > 1 && !next.length) { await apiSend("POST", ETF + "/clear"); left.clear(); }
    else {
      for (const k of gone) if (on.has(k)) { await apiSend("DELETE", `${ETF}/${encodeURIComponent(k)}`); left.delete(k); }
      for (const c of ch) if (c.held && !c.held.q && !on.has(c.key)) { await apiSend("POST", ETF, { symbol: c.key }); left.add(c.key); }
      const send = (l: Holding[]) => JSON.stringify(toLots(l));
      if (send(next) !== send(rows)) { await apiSend("PUT", ETF + "/book", { portfolios: pfs, lots: toLots(next) }); ch.forEach((c) => { if (c.held) left.add(c.key); else left.delete(c.key); }); }
    }
    next.forEach((h) => seen.etf.set(h.id, h));
    cur = { ...cur, etf: { rows: next, pfs, on: left, shown: shownAfter(shown, rows, next) } };
  }

  const lineOf = (h: Holding): Line => {
    const a = amounts.get(h.id), whole = a && a.invested != null && Math.abs(a.units - h.qty) < 1e-6 && Math.abs((a.invested / a.units) - h.price) < 0.0001;
    return { units: String(h.qty), ...(whole ? { invested: String(a.invested) } : h.price > 0 ? { avgCost: String(h.price) } : {}), ...(h.date ? { boughtOn: h.date } : {}), pf: h.pf ?? DEFAULT_PF, side: h.side === "sell" ? "sell" : "buy" };
  };
  const plain = (l: Line[]) => l.every((x) => x.side === "buy") && new Set(l.map((x) => JSON.stringify(x))).size === l.length;

  async function mfs(ch: Keyed[], was: PageList | null, now: PageList) {
    const { rows, shown } = cur.mf, next = rowsBack(rows, shown, ch, seen.mf, false), ids = new Map(cur.mf.funds);
    const at = (h: Holding) => ({ ...h, pf: h.pf === DEFAULT_PF && !rows.some((r) => r.pf === DEFAULT_PF) ? cur.mf.first : h.pf });
    const gone = ch.filter((c) => !c.held && !c.sales.length), txt = (l: PageList) => JSON.stringify(keyedOf(l, "mf"));
    let back = false;
    if (cleared && cleared.was === txt(now)) back = await apiSend("POST", MF + "/undo-clear").then(() => true, () => false);     // within its 10 seconds the server puts back exactly what was there
    cleared = null;
    if (back) { cur = { ...cur, mf: { ...cur.mf, rows: next } }; return; }
    if (gone.length > 1 && !next.length) {
      await apiSend("POST", MF + "/clear"); ids.clear(); if (was) cleared = { was: txt(was) };
    } else {
      const batch = new Map<string, { code: number; folio: string; units: string; invested: string | null; boughtOn: string | null }[]>();
      for (const c of ch) {
        const id = ids.has(c.key) ? c.key : alias.get(c.key), mine = next.filter((r) => r.symbol === c.key && r.owned && r.qty > 0).map((r) => lineOf(at(r)));
        if (id && ids.has(id)) {
          if (!c.held && !c.sales.length) { await apiSend("DELETE", `${MF}/${id}`); ids.delete(id); }
          else await apiSend("PUT", `${MF}/${id}`, { lots: mine });
          continue;
        }
        if (!c.held && !c.sales.length) continue;
        const row = now.PF.mf.find((h) => h.id === c.key), f = funds.get(c.key) ?? { code: row?.code ?? Number(c.key), folio: row?.folio ?? "" };
        if (!f.code) throw new Error("bad fund");
        funds.set(c.key, f);
        if (mine.length && plain(mine)) {
          for (const x of mine) batch.set(x.pf, [...(batch.get(x.pf) ?? []), { ...f, units: x.units, invested: x.invested ?? (x.avgCost ? String(+(Number(x.avgCost) * Number(x.units)).toFixed(2)) : null), boughtOn: x.boughtOn ?? null }]);
          continue;
        }
        const buy = mine.find((x) => x.side === "buy");
        const r = await apiSend<{ id: string }>("POST", MF, buy ? { ...f, ...buy } : { ...f, follow: true });
        alias.set(c.key, r.id); ids.set(r.id, f);
        if (mine.length > 1) await apiSend("PUT", `${MF}/${r.id}`, { lots: mine });
      }
      for (const [pf, items] of batch) await apiSend("POST", MF + "/import-commit", { items, existing: "skip", pf, dates: "buy" });
    }
    next.forEach((h) => seen.mf.set(h.id, h));
    cur = { ...cur, mf: { ...cur.mf, rows: next, funds: ids, shown: shownAfter(shown, rows, next) } };
  }

  async function run(now: PageList, was: PageList | null) {
    const d = (k: Kind) => changedKeys(was ? keyedOf(was, k) : [], keyedOf(now, k)), eq = d("eq"), etf = d("etf"), mf = d("mf");
    const acc = JSON.stringify(now.ACC) !== JSON.stringify(was?.ACC ?? []), kinds: Kind[] = [...(eq.length || acc ? ["eq" as const] : []), ...(etf.length ? ["etf" as const] : []), ...(mf.length ? ["mf" as const] : [])];
    try {
      const none = (["eq", "mf", "etf"] as const).find((k) => kinds.includes(k) && cur.missing?.[k]);
      if (none) throw Object.assign(new Error("list not loaded"), { body: { detail: `Your ${NAMED[none]} portfolio has not loaded, so nothing was saved. Reload the page and try again.` } });
      if (eq.length || acc) await equity(eq, now.ACC);
      if (etf.length) await etfs(etf);
      if (mf.length) await mfs(mf, was, now);
    } catch (e) { waiting--; deps.after(kinds, false); throw new Error(whyNot(e)); }
    waiting--; deps.after(kinds, true);
  }

  return {
    save(now: PageList, was: PageList | null): Promise<void> { waiting++; const p = queue.then(() => run(now, was)); queue = p.catch(() => undefined); return p; },
    /** The lists read again from the server; taken only when no save is on its way. */
    reset(s: Stored) { learn(s); if (!waiting) cur = s; },
    busy: () => waiting > 0,
  };
}
/** Rows that were left out of the page stay left out; every other row is one the page shows. */
function shownAfter(shown: Set<string>, was: Holding[], now: Holding[]): Set<string> {
  const out = new Set(was.filter((r) => !shown.has(r.id)).map((r) => r.id));
  return new Set(now.filter((r) => !out.has(r.id)).map((r) => r.id));
}
