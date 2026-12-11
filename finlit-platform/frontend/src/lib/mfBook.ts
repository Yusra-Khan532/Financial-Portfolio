// Task #235 phase 3b (the 18 Nov portfolios pack, C1, C5, C6): the MF portfolio's platforms (an app, a broker or the fund house) and each buy and sale.
// The lines are shaped like the Equity page's rows (lib/portfolio Holding): the row key is the holding's id, units are the quantity and the NAV the price, so
// lib/ledger works them out first in, first out within each fund and platform, and the Equity page's parts show them. A change to a fund's lines is saved
// with PUT /api/me/mf-portfolio/{id} after a short pause. Information only, not investment advice.
import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { apiGet, apiSend } from "./api";
import { DEFAULT_PF, type Holding, type Portfolio } from "./portfolio";
import type { Line, MfPortfolio } from "./mfPortfolio";

const BASE = "/api/me/mf-portfolio";
/** Task #493 (A1, A3): what removing a platform changed. */
export type RemoveResult = { status: string; movedLines: number; deletedLines: number; removedFunds: number; funds: string[]; to: string | null };
const KEY = ["mf-portfolio"];
export const keyOf = (holdingId: string) => holdingId.toUpperCase();
/** The list's own query (lib/mfPortfolio useMfPortfolio: every platform, or one with "pf"), not the risk or mix readings under the same key. */
const isList = (k: readonly unknown[]) => k.length === 1 || k[1] === "pf";
/** A stored line as a page row: NAV = amount ÷ units. */
export const lineRow = (hid: string, l: Line): Holding => ({ id: l.id, symbol: keyOf(hid), qty: l.units, price: l.invested != null && l.units > 0 ? Math.round((l.invested / l.units) * 10000) / 10000 : 0,
  ...(l.boughtOn ? { date: l.boughtOn } : {}), owned: true, pf: l.pf, ...(l.side === "sell" ? { side: "sell" as const } : {}) });
const uid = () => "n" + Math.random().toString(36).slice(2, 10);
/** The server's lines of every fund (held and sold in full) as page rows. */
export const linesOf = (all: MfPortfolio): Holding[] => [...all.holdings.flatMap((h) => (h.lines ?? []).map((l) => lineRow(h.id, l))), ...(all.sold ?? []).flatMap((h) => h.lines.map((l) => lineRow(h.id, l)))];
/** A fund only followed (no lines), as a row: a name in the first platform, so its row offers "add a buy" (counted, not valued). */
export const fundNameRows = (all: MfPortfolio | undefined, rows: Holding[], first: string): Holding[] =>
  (all?.holdings ?? []).filter((h) => !rows.some((r) => r.symbol === keyOf(h.id))).map((h): Holding => ({ id: `name-${keyOf(h.id)}`, symbol: keyOf(h.id), qty: 1, price: 0, owned: false, pf: first }));
/** Developer file 33: the rows of the MF list as the MF page reads them, for a page that only reads it (All my investments, each platform's funds). */
export const mfRows = (all: MfPortfolio, first: string): Holding[] => { const rows = linesOf(all); return [...rows, ...fundNameRows(all, rows, first)]; };

export function useMfBook(on: boolean, all: MfPortfolio | undefined) {
  const qc = useQueryClient();
  const [pfs, setPfs] = useState<Portfolio[]>([]), [rows, setRows] = useState<Holding[]>([]), [err, setErr] = useState<string | null>(null);
  // task #629: the funds whose change is being saved and read back (their XIRR is worked out by the server on that read): the page says "Working out…"
  const [saving, setSaving] = useState<Set<string>>(() => new Set());
  const busy = useCallback((sym: string, on: boolean) => setSaving((c) => { if (c.has(sym) === on) return c; const n = new Set(c); if (on) n.add(sym); else n.delete(sym); return n; }), []);
  const cur = useRef(rows); cur.current = rows;
  const pending = useRef(new Map<string, ReturnType<typeof setTimeout>>());
  const ids = useMemo(() => new Map([...(all?.holdings ?? []), ...(all?.sold ?? [])].map((h) => [keyOf(h.id), h.id])), [all]);
  useEffect(() => { if (on) apiGet<{ portfolios: Portfolio[] }>(BASE + "/book").then((b) => setPfs(b.portfolios)).catch(() => setErr("Your platforms could not be loaded.")); }, [on]);
  // the server's lines are the truth whenever the list is read again (after a save, an import or a clear); rows still being typed stay
  useEffect(() => {
    if (!all) return;
    const fromServer = linesOf(all);
    setRows((old) => [...fromServer, ...old.filter((r) => r.owned && !(r.qty > 0) && !fromServer.some((x) => x.symbol === r.symbol && x.id === r.id))]);
  }, [all]);
  const saveFund = useCallback((sym: string) => {
    const t = pending.current.get(sym); if (t) clearTimeout(t);
    busy(sym, true);
    pending.current.set(sym, setTimeout(async () => {
      pending.current.delete(sym);
      const hid = ids.get(sym); if (!hid) { busy(sym, false); return; }
      const lots = cur.current.filter((r) => r.symbol === sym && r.owned && r.qty > 0).map((r) => ({ units: String(r.qty), ...(r.price > 0 ? { avgCost: String(r.price) } : {}), ...(r.date ? { boughtOn: r.date } : {}), pf: r.pf ?? DEFAULT_PF, side: r.side === "sell" ? "sell" : "buy" }));
      // task #629: "Working out…" lasts until the list (with the server's new XIRR) is read again; the other readings (risk, mix) refresh on their own
      try { await apiSend("PUT", `${BASE}/${hid}`, { lots }); setErr(null); void qc.invalidateQueries({ queryKey: KEY, predicate: (x) => !isList(x.queryKey) }); await qc.invalidateQueries({ queryKey: KEY, predicate: (x) => isList(x.queryKey) }); }
      catch (e) { setErr((e as { body?: { detail?: { detail?: string } } })?.body?.detail?.detail ?? "Your change could not be saved. Please try again."); }
      finally { if (!pending.current.has(sym)) busy(sym, false); }
    }, 900));
  }, [ids, qc, busy]);
  const set = (sym: string, f: (hs: Holding[]) => Holding[]) => { setRows((hs) => { const n = f(hs); cur.current = n; return n; }); saveFund(sym); };
  const symOf = (id: string) => cur.current.find((x) => x.id === id)?.symbol ?? (id.startsWith("name-") ? id.slice(5) : "");
  const store = {
    add: (h: Omit<Holding, "id">) => set(h.symbol, (hs) => [...hs, { ...h, id: uid() }]),
    update: (id: string, h: Partial<Holding>) => { const sym = h.symbol ?? symOf(id);
      set(sym, (hs) => (hs.some((x) => x.id === id) ? hs.map((x) => (x.id === id ? { ...x, ...h } : x)) : id.startsWith("name-") ? [...hs, { qty: 0, price: 0, ...h, symbol: sym, id: uid() }] : hs)); },
    remove: (id: string) => { const sym = symOf(id); set(sym, (hs) => hs.filter((x) => x.id !== id)); },
  };
  const savePfs = (p: Portfolio[]) => { setPfs(p); apiSend("PUT", BASE + "/book", { portfolios: p }).then(() => qc.invalidateQueries({ queryKey: KEY })).catch(() => setErr("Your platforms could not be saved. Please try again.")); };
  const accounts = {
    add: (a: { name: string; broker?: string }, list: Portfolio[]) => { const id = "p" + Math.random().toString(36).slice(2, 9); savePfs([...list, { ...a, id, created: new Date().toISOString().slice(0, 10) }]); return id; },
    rename: (id: string, name: string, list: Portfolio[]) => savePfs(list.map((x) => (x.id === id ? { ...x, name } : x))),
    // task #493 (developer file 42, A1): the server removes the platform and moves its buys and sales to another platform, or deletes them, as the member
    // chose; saving the list never deletes a line. The answer says how many lines and which funds.
    remove: async (id: string, list: Portfolio[], then: "move" | "delete", to?: string): Promise<RemoveResult | null> => {
      try {
        const r = await apiSend<RemoveResult>("POST", BASE + "/book/remove", { id, then, ...(then === "move" ? { to } : {}) });
        setPfs(list.filter((x) => x.id !== id)); setErr(null); qc.invalidateQueries({ queryKey: KEY }); return r;
      } catch (e) { setErr((e as { body?: { detail?: string } })?.body?.detail ?? "That platform could not be removed. Please try again."); return null; }
    },
  };
  // a fund only followed (no lines) reads as a name in the first platform, so its row offers "add a buy"
  const first = pfs[0]?.id ?? DEFAULT_PF;
  const withNames = [...rows, ...fundNameRows(all, rows, first)];
  return { rows: withNames, pfs, err, store, accounts, saving, get: () => [...cur.current, ...withNames.filter((h) => !h.owned)] };
}
