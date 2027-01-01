// Task #929: the member's list as the portfolio pages show it, and the stored rows after a change. Made-up shares and figures.
import { describe, expect, it } from "vitest";
import type { Holding } from "../lib/portfolio";
import { bookOf, changedKeys, rowsBack, type Keyed, average } from "./books";

const R = (id: string, symbol: string, qty: number, price: number, x: Partial<Holding> = {}): Holding => ({ id, symbol, qty, price, owned: true, ...x });
const ROWS: Holding[] = [
  R("a1", "AAA", 10, 100, { date: "2025-01-10", note: "first", isin: "INE000A01011" }), R("a2", "AAA", 5, 200, { date: "2025-06-10" }), R("a3", "AAA", 12, 300, { date: "2026-05-01", side: "sell" }),
  R("b1", "BBB", 1, 0, { owned: false }),
  R("c1", "CCC", 7, 50, { priceFrom: "rate", priceOn: "2026-01-01" }), R("c2", "CCC", 3, 60, { pf: "x2", date: "2026-02-01" }),
  R("d1", "DDD", 4, 10, { date: "2025-01-01" }), R("d2", "DDD", 4, 20, { date: "2026-04-10", side: "sell" }),
  R("e1", "EEE", 2, 10, { date: "2026-01-01" }), R("e2", "EEE", 9, 20, { date: "2026-04-10", side: "sell" }),
];
const load = (rows: Holding[]) => { const b = bookOf(rows, "eq", (k) => k), keys = [...new Set([...b.held.keys(), ...b.sales.map((s) => s.s)])];
  return { b, keyed: keys.map((key): Keyed => ({ key, held: b.held.get(key) ?? null, sales: b.sales.filter((s) => s.s === key) })) }; };
const change = (rows: Holding[], f: (k: Keyed[]) => Keyed[], seen = new Map(rows.map((r) => [r.id, r]))) => {
  const { b, keyed } = load(rows), now = f(structuredClone(keyed)); return rowsBack(rows, b.shown, changedKeys(keyed, now), seen, true);
};
const of = (rows: Holding[], s: string) => rows.filter((r) => r.symbol === s);

describe("the list as the pages show it", () => {
  const { b } = load(ROWS);
  it("shows what is left of each buy, and every sale with the buys it used", () => {
    expect(b.held.get("AAA")).toEqual({ q: 3, b: 200, dt: "2025-06-10", ac: "main", lid: "a2" });
    expect(b.sales.filter((s) => s.s === "AAA").map((s) => [s.id, s.q, s.b, s.lid])).toEqual([["a3", 10, 100, "a1"], ["a3", 2, 200, "a2"]]);
    expect(b.held.has("DDD")).toBe(false);                                           // sold in full: only in Booked profit
  });
  it("keeps a share added by name only on the list, with no quantity", () => expect(b.held.get("BBB")).toEqual({ q: null, b: null, dt: "", ac: "main" }));
  it("adds a share's accounts together and says which account each buy is in", () => {
    expect(b.held.get("CCC")).toMatchObject({ q: 10, b: 53, buys: [{ q: 3, lid: "c2" }, { q: 7, lid: "c1", ac: "main" }], ac: "x2" });
  });
  it("counts the sales it leaves out", () => { expect(b.odd).toBe(1); expect(b.held.get("EEE")!.q).toBe(2); });
});

describe("a change goes back to the stored rows", () => {
  it("changes nothing when nothing changed", () => expect(change(ROWS, (k) => k)).toEqual(ROWS));
  it("a new price keeps the row, its note and its sales, and drops only the statement mark", () => {
    const r = change(ROWS, (k) => { k.find((x) => x.key === "AAA")!.held!.b = 210; return k; });
    expect(of(r, "AAA")).toEqual([{ ...ROWS[1], price: 210 }, ROWS[0], ROWS[2]]);
    const c = change(ROWS, (k) => { k.find((x) => x.key === "CCC")!.held!.buys![1].b = 55; return k; });
    expect(of(c, "CCC").find((x) => x.id === "c1")).toEqual({ id: "c1", symbol: "CCC", qty: 7, price: 55, owned: true });
    expect(of(c, "CCC").find((x) => x.id === "c2")).toEqual(ROWS[5]);
    expect(r.filter((x) => x.symbol !== "AAA")).toEqual(ROWS.filter((x) => x.symbol !== "AAA"));
  });
  it("a sale adds one sale row and leaves the buy whole; reading it again gives the same list", () => {
    const r = change(ROWS, (k) => { const x = k.find((y) => y.key === "CCC")!; x.held!.buys![0].q = 1; x.held!.q = 8; x.sales.push({ k: "eq", s: "CCC", n: "CCC", ac: "x2", q: 2, b: 60, dt: "2026-02-01", sd: "2026-07-01", p: 70, m: 12, id: "usale1", lid: "c2" }); return k; });
    expect(of(r, "CCC").find((x) => x.id === "c2")!.qty).toBe(3);
    expect(of(r, "CCC").find((x) => x.id === "usale1")).toMatchObject({ qty: 2, price: 70, date: "2026-07-01", side: "sell", pf: "x2" });
    expect(load(r).b.held.get("CCC")!.q).toBe(8);
  });
  it("a sale from a file whose buy is not on the list keeps its cost", () => {
    const r = change(ROWS, (k) => [...k, { key: "ZZZ", held: null, sales: [{ k: "eq", s: "ZZZ", n: "Z", ac: "main", q: 5, b: 10, dt: "", sd: "2026-07-01", p: 12, m: 12, id: "f1", f: 1 }] }]);
    const z = load(r).b; expect(z.held.has("ZZZ")).toBe(false); expect(z.sales.filter((s) => s.s === "ZZZ")).toMatchObject([{ q: 5, b: 10, p: 12 }]);
  });
  it("removing a holding removes its rows, and undo gives back the very same ones", () => {
    const seen = new Map(ROWS.map((r) => [r.id, r])), gone = change(ROWS, (k) => k.filter((x) => x.key !== "AAA"), seen);
    expect(of(gone, "AAA")).toEqual([]);
    const { b, keyed } = load(gone), before = load(ROWS).keyed, back = rowsBack(gone, b.shown, changedKeys(keyed, before), seen, true);
    expect(new Set(of(back, "AAA").map((x) => JSON.stringify(x)))).toEqual(new Set(of(ROWS, "AAA").map((x) => JSON.stringify(x))));
  });
  it("a sale the page does not count stays stored after a change", () => {
    const r = change(ROWS, (k) => { k.find((x) => x.key === "EEE")!.held!.b = 11; return k; });
    expect(of(r, "EEE")).toEqual([{ ...ROWS[8], price: 11 }, ROWS[9]]);
  });
  it("a name gets its first buy in place of the name row; losing its buys makes it a name again", () => {
    const r = change(ROWS, (k) => { Object.assign(k.find((x) => x.key === "BBB")!.held!, { q: 3, b: 9 }); return k; });
    expect(of(r, "BBB")).toMatchObject([{ qty: 3, price: 9, owned: true }]);
    expect(of(change(r, (k) => { const h = k.find((x) => x.key === "BBB")!.held!; h.q = null; h.b = null; delete h.lid; return k; }), "BBB")).toMatchObject([{ qty: 1, price: 0, owned: false }]);
  });
});

describe("average", () => {
  it("one price stays exactly that price, so an undo stores what was there", () => {
    expect(average([{ q: 12, b: 213.31 }])).toBe(213.31);
    expect(average([{ q: 7, b: 0.1 }, { q: 3, b: 0.1 }])).toBe(0.1);
    expect(average([{ q: 1, b: 10 }, { q: 3, b: 20 }, { q: 5, b: null }])).toBe(17.5);
    expect(average([{ q: 5, b: null }])).toBeNull();
  });
});
