// Task #929: what a change on the portfolio pages sends to the site. Made-up holdings; the network is a list of the calls made.
import { beforeEach, describe, expect, it, vi } from "vitest";
const calls: [string, string, unknown][] = []; let fail: unknown = null;
vi.mock("../lib/api", () => ({ apiSend: vi.fn(async (m: string, u: string, b?: unknown) => { calls.push([m, u, b]); if (fail) throw fail; return { id: "new-1" }; }), apiGet: vi.fn() }));
vi.mock("../lib/account", () => ({ savePortfolio: vi.fn(async (h: unknown, p: unknown) => { calls.push(["PUT", "/api/me/portfolio", { h, p }]); if (fail) throw fail; }) }));
import { portfolio, type Holding } from "../lib/portfolio";
import { bookOf } from "./books";
import { createSaver, type PageList, type Stored } from "./save";

const EQ: Holding[] = [{ id: "a", symbol: "AAA", qty: 10, price: 100, owned: true, date: "2026-01-05", note: "n" }];
const ET: Holding[] = [{ id: "e1", symbol: "ETFA", qty: 5, price: 20, owned: true, pf: "main" }];
const FU: Holding[] = [{ id: "l1", symbol: "f1", qty: 100.123, price: 10.0123, owned: true, pf: "p1" }];
const stored = (): Stored => ({ eq: { holdings: EQ }, eqShown: new Set(["a"]), etf: { rows: ET, pfs: [], shown: new Set(["e1"]), on: new Set(["ETFA", "ETFB"]) },
  mf: { rows: FU, shown: new Set(["l1"]), first: "p1", funds: new Map([["f1", { code: 11, folio: "77" }]]), amounts: new Map([["l1", { units: 100.123, invested: 1002.46 }]]) } });
const page = (): PageList => { const h = (r: Holding[], k: "eq" | "mf" | "etf") => [...bookOf(r, k, (x) => x).held].map(([key, v]) => ({ ...v, s: key, id: key }));
  return { PF: { eq: h(EQ, "eq"), mf: h(FU, "mf"), etf: [...h(ET, "etf"), { q: null, b: null, dt: "", ac: "", s: "ETFB", id: "ETFB" }], sx: [] }, ACC: [{ id: "main", n: "My portfolio" }] } as PageList; };
const go = async (f: (p: PageList) => void, s = createSaver(stored(), { isinOf: () => "INE000A01011", after: () => undefined }), was = page()) => { const now = structuredClone(was); f(now); await s.save(now, was); return { s, now, was }; };
beforeEach(() => { calls.length = 0; fail = null; portfolio.replace({ holdings: EQ }); });

describe("saving a change", () => {
  it("nothing is saved onto a list that has not loaded, since a save replaces what is stored", async () => {
    for (const k of ["eq", "mf", "etf"] as const) {
      const s = createSaver({ ...stored(), missing: { [k]: true } }, { isinOf: () => null, after: () => undefined });
      const now = page(); if (k === "eq") now.PF.eq[0].b = 1; else now.PF[k][0].q = 1;
      now.PF[k === "eq" ? "etf" : "eq"][0].q = 2;                              // a change to another list in the same save waits with it: all or nothing
      await expect(s.save(now, page())).rejects.toThrow(/has not loaded, so nothing was saved/);
      expect(calls, k).toEqual([]);
    }
  });
  it("sends nothing when nothing changed", async () => { await go(() => undefined); expect(calls).toEqual([]); });
  it("Equity: the whole list once, with the row's id and note kept", async () => {
    await go((p) => { p.PF.eq[0].b = 110; });
    expect(calls).toEqual([["PUT", "/api/me/portfolio", { h: [{ ...EQ[0], price: 110 }], p: [] }]]); expect(portfolio.get().holdings[0].price).toBe(110);
  });
  it("Equity: a second account names both", async () => {
    await go((p) => { p.ACC.push({ id: "p2", n: "Broker two" }); p.PF.eq.push({ s: "BBB", q: 2, b: null, dt: "", ac: "p2" }); });
    const b = calls[0][2] as { h: Holding[]; p: { id: string; name: string }[] };
    expect(b.p.map((x) => [x.id, x.name])).toEqual([["main", "My portfolio"], ["p2", "Broker two"]]);
    expect(b.h[1]).toMatchObject({ symbol: "BBB", qty: 2, price: 0, pf: "p2", owned: true, isin: "INE000A01011" }); expect(b.h[1].id).toMatch(/^[a-z0-9]{1,16}$/);
  });
  it("Equity: an account is renamed, the one unnamed account too", async () => {
    await go((p) => { p.ACC[0].n = "Long term"; });
    expect(calls).toHaveLength(1); expect(calls[0][2]).toMatchObject({ h: [{ id: EQ[0].id }], p: [{ id: "main", name: "Long term" }] });
  });
  it("Equity: an account that is removed takes its rows with it, the ones the page does not show too; an undo brings all of it back", async () => {
    const two = { id: "p2", name: "Broker two", broker: "zerodha", created: "2025-01-02" }, mine = { ...EQ[0], pf: undefined }, other = { ...EQ[0], id: "b1", symbol: "BBB", pf: "p2" }, hidden = { ...EQ[0], id: "b2", symbol: "BBB", qty: 7, pf: "p2", owned: false }, named = { ...EQ[0], id: "a2", symbol: "BBB", qty: 1, price: 0, owned: false };
    const s0 = stored(), s = createSaver({ ...s0, eq: { holdings: [mine, other, hidden, named], portfolios: [{ id: "main", name: "My portfolio" }, two] }, eqShown: new Set([mine.id, "b1"]) }, { isinOf: () => null, after: () => undefined });
    const was = page(); was.ACC.push({ id: "p2", n: "Broker two" }); was.PF.eq.push({ s: "BBB", q: other.qty, b: other.price, dt: other.date ?? "", ac: "p2", buys: [{ q: other.qty, b: other.price, dt: other.date ?? "", ac: "p2", lid: "b1" }] } as never);
    const now = structuredClone(was); now.ACC.pop(); now.PF.eq.pop();
    type Sent = { h: Holding[]; p: unknown[] };
    await s.save(now, was); expect((calls[0][2] as Sent).h.map((h) => h.id)).toEqual([mine.id, "a2"]); expect((calls[0][2] as Sent).p).toHaveLength(1);
    await s.save(was, now); expect((calls[1][2] as Sent).h.map((h) => h.id).sort()).toEqual([mine.id, "a2", "b1", "b2"].sort()); expect((calls[1][2] as Sent).p[1]).toEqual(two);
  });
  it("ETFs: buys go in the book; a removed one is removed from the list", async () => {
    await go((p) => { p.PF.etf[1].q = 3; p.PF.etf[1].b = 9; });
    expect(calls).toHaveLength(1); expect(calls[0].slice(0, 2)).toEqual(["PUT", "/api/me/etf-portfolio/book"]);
    expect((calls[0][2] as { lots: unknown[] }).lots).toMatchObject([{ id: "e1", symbol: "ETFA", qty: 5, price: 20 }, { symbol: "ETFB", qty: 3, price: 9, side: "buy" }]);
    calls.length = 0; await go((p) => { p.PF.etf.pop(); }); expect(calls).toEqual([["DELETE", "/api/me/etf-portfolio/ETFB", undefined]]);
  });
  it("Funds: a sale keeps the buy's exact amount and platform", async () => {
    await go((p) => { p.PF.mf[0].q = 90.123; p.PF.sx.push({ k: "mf", s: "f1", n: "F", ac: "p1", q: 10, b: 10.0123, dt: "", sd: "2026-06-01", p: 12, m: 12, id: "u1", lid: "l1" }); });
    expect(calls).toEqual([["PUT", "/api/me/mf-portfolio/f1", { lots: [{ units: "100.123", invested: "1002.46", pf: "p1", side: "buy" }, { units: "10", avgCost: "12", boughtOn: "2026-06-01", pf: "p1", side: "sell" }] }]]);
  });
  it("Funds: many new ones go in one call to the first platform; a followed one is added by name", async () => {
    await go((p) => { p.PF.mf.push({ id: "21", code: 21, q: 5, b: 10, dt: "2026-01-01", ac: "" }, { id: "22", code: 22, q: 2, b: null, dt: "", ac: "" }, { id: "23", code: 23, q: null, b: null, dt: "", ac: "" }); });
    expect(calls).toEqual([["POST", "/api/me/mf-portfolio", { code: 23, folio: "", follow: true }],
      ["POST", "/api/me/mf-portfolio/import-commit", { items: [{ code: 21, folio: "", units: "5", invested: "50", boughtOn: "2026-01-01" }, { code: 22, folio: "", units: "2", invested: null, boughtOn: null }], existing: "skip", pf: "p1", dates: "buy" }]]);
  });
  it("Funds: removing and undoing gives the fund back with its folio and amount", async () => {
    const { s, now, was } = await go((p) => { p.PF.mf = []; }); expect(calls).toEqual([["DELETE", "/api/me/mf-portfolio/f1", undefined]]); calls.length = 0;
    await s.save(was, now); expect(calls[0]).toEqual(["POST", "/api/me/mf-portfolio/import-commit", { items: [{ code: 11, folio: "77", units: "100.123", invested: "1002.46", boughtOn: null }], existing: "skip", pf: "p1", dates: "buy" }]);
  });
  it("a refusal says the site's words, and the next change starts from the list as it was", async () => {
    fail = { body: { detail: { detail: "Your plan includes 5 shares." } } };
    const s = createSaver(stored(), { isinOf: () => null, after: () => undefined });
    await expect(go((p) => { p.PF.eq.push({ s: "BBB", q: 1, b: 1, dt: "", ac: "main" }); }, s)).rejects.toThrow("Your plan includes 5 shares. Your list is as it was.");
    expect(portfolio.get().holdings).toEqual(EQ);
    fail = null; calls.length = 0; await go((p) => { p.PF.eq[0].b = 1; }, s); expect((calls[0][2] as { h: Holding[] }).h).toHaveLength(1);
  });
});
