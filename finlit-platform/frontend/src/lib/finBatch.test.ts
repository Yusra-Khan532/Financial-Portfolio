// Task #660 (A1c, 01-n2): the Dashboard's companies' financials go out as one call, not one per company.
import { afterEach, describe, expect, it, vi } from "vitest";
import { BATCH_MAX, financialsOf } from "./finBatch";

afterEach(() => { vi.unstubAllGlobals(); vi.useRealTimers(); });
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
const paths = (f: ReturnType<typeof vi.fn>) => f.mock.calls.map((c) => new URL(String(c[0]), "http://x").pathname + new URL(String(c[0]), "http://x").search);

describe("financialsOf", () => {
  it("asks for every company asked in the same moment in one call (the test that would have caught 137 calls)", async () => {
    const f = vi.fn(async (u: string) => json({ items: Object.fromEntries(new URL(u, "http://x").searchParams.get("symbols")!.split(",").map((s) => [s, { yearly: { s } }])) }));
    vi.stubGlobal("fetch", f);
    const syms = Array.from({ length: 40 }, (_, i) => `CO${i}`);
    const got = await Promise.all([...syms, "co3", "CO5"].map((s) => financialsOf<{ yearly: { s: string } }>(s)));
    expect(f).toHaveBeenCalledTimes(1);
    expect(paths(f)[0]).toMatch(/^\/api\/batch\/stocks\/financials\?symbols=CO0,CO1,/);
    expect(got.map((g) => g.yearly.s)).toEqual([...syms, "CO3", "CO5"]);
  });

  it("a company with nothing stored is asked of the single route, which prepares it as before", async () => {
    const f = vi.fn(async (u: string) => (String(u).includes("/batch/") ? json({ items: { RELIANCE: { a: 1 }, NEWCO: null } }) : json({ b: 2 })));
    vi.stubGlobal("fetch", f);
    expect(await Promise.all([financialsOf("RELIANCE"), financialsOf("NEWCO")])).toEqual([{ a: 1 }, { b: 2 }]);
    expect(paths(f)).toEqual(["/api/batch/stocks/financials?symbols=RELIANCE,NEWCO", "/api/stocks/NEWCO/financials"]);
  });

  it("if the one call fails, each company is asked of the single route (never an empty card)", async () => {
    const f = vi.fn(async (u: string) => (String(u).includes("/batch/") ? json({ detail: "busy" }, 503) : json({ s: new URL(u, "http://x").pathname.split("/")[3] })));
    vi.stubGlobal("fetch", f);
    expect(await Promise.all([financialsOf("A1"), financialsOf("B2")])).toEqual([{ s: "A1" }, { s: "B2" }]);
    expect(f).toHaveBeenCalledTimes(3);
  });

  it("a single route that still fails reaches the card as an error, as before", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => json({ detail: "x" }, 500)));
    await expect(financialsOf("ZZ")).rejects.toBeTruthy();
  });

  it("more than the server's limit go out in calls of BATCH_MAX", async () => {
    const f = vi.fn(async (u: string) => json({ items: Object.fromEntries(new URL(u, "http://x").searchParams.get("symbols")!.split(",").map((s) => [s, {}])) }));
    vi.stubGlobal("fetch", f);
    await Promise.all(Array.from({ length: BATCH_MAX + 10 }, (_, i) => financialsOf(`S${i}`)));
    expect(f).toHaveBeenCalledTimes(2);
  });
});
