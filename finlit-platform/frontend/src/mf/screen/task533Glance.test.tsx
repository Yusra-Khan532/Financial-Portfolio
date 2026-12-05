// @vitest-environment jsdom
// Task #533 (team, 4 Dec 2026, screenshot of /funds/screener with a red box on "Result at a glance ... Show"): "result at a glance shall be hidden at start".
// The section is closed every time the page opens (desktop and phone), its heading and the Show button stay in view, one line under the heading says what
// Show opens, Show opens both pictures and Hide closes them again.
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const ROW = (code: number, name: string) => ({ code, name, amc: "Alpha Mutual Fund", category: "Equity Scheme - Mid Cap Fund", plan: "Direct", option: "Growth", optionClass: "Growth", nav: 10,
  navDate: "2026-10-20", change: 0.2, active: true, r1y: 5, r3y: 12, r5y: null, noReturns: null, ter: 0.6, aum: 1200, fall3y: -14, x: { risk: { vol3: 15 }, rank: {}, ex: {}, category: {} } });
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  apiGet: vi.fn(async (path: string) => {
    if (path.startsWith("/api/mf/scores")) return { locked: true, total: 0, items: [] };
    if (path.startsWith("/api/mf/filters")) return { totals: { schemes: 2, active: 2, withHistory: 2 }, amcs: [], categories: [], dataDate: "2026-10-20", screen: {
      total: 2, numeric: {}, type: { equity: 2 }, subs: [], cap: {}, style: {}, mat: {}, struct: {}, amcs: [], house: {}, plans: {}, options: {}, inst: {}, status: { active: 2, stopped: 0 }, fresh: {},
      aumbasis: {}, aumrank: {}, exit: {}, chk: {}, chk_each: {}, tick: {}, rk: {}, tags: [], sectors: [], portfolio: {}, cflow: {}, cstreak: {}, csize: {},
      built: { rows: 2, run: "2026-10-20", portfolioDate: null, flowMonth: "2026-09-01", tagged: 0, indexTagged: 0 },
      scatter: { points: [[1, "Alpha Mid Cap Fund", 10, 12, "equity"], [2, "Beta Fund", 6, 8, "equity"], [3, "Gamma Fund", 7, 9, "equity"]], eligible: 3, shown: 3 },
      flows: [{ key: "mid", label: "Mid Cap", months: ["2026-09"], net: [1200] }] } };
    return { total: 2, page: 1, size: 50, pages: 1, dataDate: "2026-10-20", items: [ROW(1, "Alpha Mid Cap Fund"), ROW(2, "Beta Fund")] };
  }),
}));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ has: () => false, upgrade: vi.fn(), toast: vi.fn() }), TIER: {} }));
import { MfScreenerPage } from "../../pages/MfScreener";

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
const setNarrow = (on: boolean) => vi.stubGlobal("matchMedia", (q: string) => ({ matches: on && q.includes("max-width: 900px"), media: q, addEventListener() {}, removeEventListener() {} }));
const mount = () => { const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/funds/screener"]}><Routes><Route path="/funds/screener" element={<MfScreenerPage />} /></Routes></MemoryRouter></QueryClientProvider>); };
const toggle = () => document.querySelector<HTMLButtonElement>(".mfs-glance-h > .btn")!;
beforeEach(() => { setNarrow(false); try { localStorage.clear(); } catch { /* none */ } });
afterEach(cleanup);

describe("task #533: Result at a glance is hidden at start", () => {
  for (const [view, narrow] of [["desktop", false], ["phone", true]] as const) {
    it(`${view}: closed on arrival, with its heading, a Show button and a line saying what Show opens`, async () => {
      setNarrow(narrow);
      mount(); await screen.findAllByText("Alpha Mid Cap Fund");
      expect(screen.getByRole("heading", { name: "Result at a glance" })).toBeTruthy();
      expect(document.getElementById("mfs-glance")).toBeNull();
      expect(screen.queryByRole("heading", { name: "Return against risk" })).toBeNull();
      expect(screen.queryByRole("heading", { name: "Where the money is moving" })).toBeNull();
      const b = toggle();
      expect(b.textContent).toBe("Show");
      expect(b.getAttribute("aria-expanded")).toBe("false");
      expect(b.getAttribute("aria-controls")).toBe("mfs-glance");
      const sub = document.getElementById("mfs-gl533-sub")!;
      expect(sub.textContent).toBe("Two pictures of this result: return against risk, and where the money is moving.");
      expect(b.getAttribute("aria-describedby")).toBe("mfs-gl533-sub");
    });
  }
  it("Show opens both pictures (and the line goes); Hide closes them again", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    fireEvent.click(screen.getByRole("button", { name: "Show" }));
    expect(document.getElementById("mfs-glance")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Return against risk" })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Where the money is moving" })).toBeTruthy();
    expect(toggle().textContent).toBe("Hide"); expect(toggle().getAttribute("aria-expanded")).toBe("true");
    expect(document.getElementById("mfs-gl533-sub")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Hide" }));
    expect(document.getElementById("mfs-glance")).toBeNull();
    expect(toggle().textContent).toBe("Show");
  });
  it("hidden at every start: opened once, the next visit opens closed again (nothing remembered)", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    fireEvent.click(screen.getByRole("button", { name: "Show" }));
    expect(document.getElementById("mfs-glance")).toBeTruthy();
    cleanup();
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    expect(document.getElementById("mfs-glance")).toBeNull();
    expect(toggle().textContent).toBe("Show");
  });
  it("the style is scoped to the screener's glance heading and its class names are used nowhere else", () => {
    const css = readFileSync(join(__dirname, "..", "..", "styles", "task533.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
    const rules = css.split("}").filter((r) => r.includes("{"));
    expect(rules.length).toBeGreaterThan(0);
    for (const r of rules) expect(r.trim()).toMatch(/^\.mfs-glance-h /);
    const src = join(__dirname, "..", "..");
    const users: string[] = [];
    // the directory entries say what each is (no separate stat before the read)
    const walk = (dir: string) => { for (const e of readdirSync(dir, { withFileTypes: true })) { const p = join(dir, e.name);
      if (e.isDirectory()) walk(p); else if (/\.(tsx?|css)$/.test(e.name) && !/\.test\./.test(e.name) && readFileSync(p, "utf8").includes("mfs-gl533")) users.push(p.slice(src.length + 1)); } };
    walk(src);
    expect(users.sort()).toEqual(["pages/MfScreener.tsx", "styles/task533.css"]);
  });
});
