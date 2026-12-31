// @vitest-environment jsdom
// Task #660 (list of 28 Dec 2026), W1 with O4, W6 and W7. W1: the Dashboard's total stood on the page before the ETFs were in, so for some seconds a day's
// gain read as a loss. O4: a member whose plan has no fund portfolio was asked for one (403) and never got a total.
import { act, cleanup, render, renderHook, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import type { ReactNode } from "react";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { DashPick } from "../../../lib/dashPick";

const net = vi.hoisted(() => ({ asked: [] as string[], etf: null as null | ((v: unknown) => void) }));
vi.mock("../../../lib/features", async (orig) => ({ ...(await orig<typeof import("../../../lib/features")>()), useFeature: () => true }));
vi.mock("../../../lib/auth", async (orig) => ({ ...(await orig<typeof import("../../../lib/auth")>()),
  useAuth: () => ({ user: { id: "u1", email: "d@finlit.example", name: "D", role: "investor", plan: "gold", verified: true }, ready: true, seesAll: false }) }));
import { FiveFigures, type TileMoney } from "./Frame";
import { SumBar, useMoney, type MoneyData } from "./Money";
import { ForYou } from "./Brief";

const answer = (v: unknown, status = 200) => new Response(JSON.stringify(v), { status, headers: { "content-type": "application/json" } });
beforeEach(() => { vi.stubGlobal("fetch", vi.fn((u: RequestInfo | URL) => {
  const p = String(u); net.asked.push(p);
  if (p.includes("/api/search/quotes")) return Promise.resolve(answer({ rows: [["TCS", 101, 1, "2026-12-28", null, null]] }));
  if (p.includes("/api/me/mf-portfolio")) return Promise.resolve(answer({ holdings: [], portfolios: [] }));
  if (p.includes("/api/me/etf-portfolio")) return new Promise<Response>((r) => { net.etf = (v) => r(answer(v)); });
  return new Promise<Response>(() => undefined);
})); });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); net.asked = []; net.etf = null; });
const wrapper = ({ children }: { children: ReactNode }) => <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>{children}</MemoryRouter></QueryClientProvider>;
const acc = [{ id: "a", name: "A", n: 1 }];
const pick = (etf: boolean) => ({ accounts: { equity: acc, mf: [], etf: etf ? acc : [] }, choice: { equity: "all", mf: "all", etf: "all" }, param: { equity: "all", mf: "all", etf: "all" },
  holdings: [{ id: "h1", symbol: "TCS", qty: 10, price: 90, owned: true, pf: "a" }], showing: null, heldIn: {}, set: vi.fn() }) as unknown as DashPick;
const read = (f: string) => readFileSync(join(__dirname, "..", "..", "..", f), "utf8");

describe("W1: no total before every kind of holding is in", () => {
  it("useMoney gives no figure while the ETF answer is on its way, and the first total it gives is the final one", async () => {
    const args = { pick: pick(true), held: new Set(["TCS"]), followed: [], watch: new Set<string>(), rows: [], funds: true } as unknown as Parameters<typeof useMoney>[0];
    const { result } = renderHook(() => useMoney(args), { wrapper });
    await waitFor(() => expect(net.etf).toBeTruthy());
    await waitFor(() => expect(result.current.loading).toBe(false));   // the shares are in: this is when the wrong total used to show
    expect(result.current.adding).toBe(true);
    expect([result.current.classes.total.value, result.current.classes.total.today, result.current.classes.total.todayPct]).toEqual([null, null, null]);
    act(() => net.etf!({ items: [{ symbol: "NIFTYBEES", name: "Nifty BeES", held: true, qty: 10, value: 5000, changePct: -2 }] }));
    await waitFor(() => expect(result.current.adding).toBe(false));
    expect(result.current.classes.total.value).toBe(6010);
    expect(result.current.classes.total.today).toBeCloseTo(10 - 102.04, 1);
  });
  it("O4: a plan with no fund portfolio is not asked for one, and does not wait for it", async () => {
    const args = { pick: pick(false), held: new Set(["TCS"]), followed: [], watch: new Set<string>(), rows: [], funds: false } as unknown as Parameters<typeof useMoney>[0];
    const { result } = renderHook(() => useMoney(args), { wrapper });
    await waitFor(() => expect(result.current.adding).toBe(false));
    expect(net.asked.filter((p) => /etf-portfolio|mf-portfolio/.test(p))).toEqual([]);
    expect(result.current.missing).toBeNull();
    expect(read("pages/Dashboard.tsx")).not.toMatch(/PLAN_FOR_PORTFOLIO/);
    expect(read("components/dashboard/MyStocks.tsx")).not.toMatch(/PLAN_FOR_PORTFOLIO/);
  });
  const D = (o: Partial<MoneyData>): MoneyData => ({ eq: [{ sym: "TCS", name: "TCS", held: true, value: 1010, today: -1, todayRs: -10 }], mfRows: [], etfRows: [], etfItems: [], classes: { total: { value: 1010, today: -10, todayPct: -1 } },
    loading: false, missing: null, counts: { eq: 1 }, ud: { eq: { up: 0, dn: 1, n: 1 }, mf: { up: 0, dn: 0, n: 0 }, etf: { up: 0, dn: 0, n: 0 } }, failed: {}, ...o }) as unknown as MoneyData;
  it("the tile, the summary bar, Dragging and Lifting say Adding up… and show no figure", () => {
    const M: TileMoney = { adding: true, today: null, todayPct: null, rose: 0, shares: 1, known: 1, loading: false };
    render(<FiveFigures money={M} alerts={{ unread: 69, own: 1, month: 3, ready: true }} follow={[]} shown={() => true} onGo={() => undefined} />, { wrapper });
    expect(screen.getByText("Your money today").closest(".fd-bt")!.textContent).toContain("Adding up…");
    expect(screen.getByText("69 unread")).toBeTruthy();   // W7: the bell's own count
    cleanup();
    const { container } = render(<ForYou d={{ money: D({ adding: true, classes: { total: { value: null, today: null, todayPct: null } } as never }), week: { mineN: 0, loading: false }, nif: null, ipos: [], today: "2026-12-28", marketOpen: false } as never} onMoney={() => undefined} />, { wrapper });
    expect(container.textContent).toContain("Adding up…");
    expect(container.textContent).not.toMatch(/Nothing you hold is|₹/);
    cleanup();
    const bar = render(<SumBar d={D({ adding: true, classes: { total: { value: null, today: null, todayPct: null } } as never })} pickName="All" />, { wrapper }).container;
    expect(bar.textContent).toContain("Adding up…");
  });
});

describe("W6, W7: a count says what it counts", () => {
  it("the whole market's count is of notices, and the Dashboard's alerts are the unread ones", () => {
    const f = read("components/dashboard/fd/Frame.tsx");
    expect(f).toContain('"notices"} about results`');
    expect(f).not.toContain("results today`");
    expect(read("pages/Dashboard.tsx")).toContain("unread: bell.unread");
  });
});
