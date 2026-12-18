// @vitest-environment jsdom
// Task #751 A4 (Chinmay Jain, 16 Dec 2026, the change spec): "Make the Preset screens panel smaller so results are visible". "Collapse the panel by default
// into a single slim bar: 'Preset screens - Show' (same slim style as the FAQ strip). Clicking Show expands the full panel exactly as it looks today;
// Hide collapses it again. All presets, group labels, tooltips, the explanatory note and the way each preset applies filters stay exactly the same."
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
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
      built: { rows: 2, run: "2026-10-20", portfolioDate: null, flowMonth: "2026-09-01", tagged: 0, indexTagged: 0 } } };
    return { total: 2, page: 1, size: 50, pages: 1, dataDate: "2026-10-20", items: [ROW(1, "Alpha Mid Cap Fund"), ROW(2, "Beta Fund")] };
  }),
}));
vi.mock("../../lib/ui", () => ({ useUI: () => ({ has: () => false, upgrade: vi.fn(), toast: vi.fn() }), TIER: {} }));
import { MfScreenerPage, presetLine } from "../../pages/MfScreener";
import { PRESETS, PRESET_GROUPS } from "../../lib/mfScreen";

vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} });
let where = "";
const Where = () => { where = useLocation().search; return null; };
const mount = (at = "/funds/screener") => { const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[at]}><Routes><Route path="/funds/screener" element={<><MfScreenerPage /><Where /></>} /></Routes></MemoryRouter></QueryClientProvider>); };
const bar = () => document.querySelector<HTMLElement>(".mfs-pbar751");
const css = readFileSync(resolve(process.cwd(), "src/styles/mfscreener751.css"), "utf8");
beforeEach(() => { vi.stubGlobal("matchMedia", (q: string) => ({ matches: false, media: q, addEventListener() {}, removeEventListener() {} })); try { localStorage.clear(); } catch { /* none */ } });
afterEach(cleanup);

describe("task #751 A4: the Preset screens panel is one slim line on arrival", () => {
  it("closed on arrival: one line in the questions line's look, 'Preset screens' and Show; no preset buttons, so the results come first", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    const b = bar()!;
    expect(b.classList.contains("pfq-card")).toBe(true);   // the "Questions about this page" box (styles/ai-top.css): its border, fill, title type and Show ▾
    const btn = b.querySelector("button")!;
    expect(btn.querySelector("b")!.textContent).toBe("Preset screens");
    expect(btn.querySelector(".pfq-show")).toBeTruthy();   // its ::after says "Show ▾", as on the questions line
    expect(btn.getAttribute("aria-expanded")).toBe("false");
    expect(btn.getAttribute("aria-controls")).toBe("mfs-presets");
    expect(document.querySelector(".mfs-presets")).toBeNull();
    expect(document.querySelectorAll(".mfs-preset")).toHaveLength(0);
    // the line sits where the panel sat: before the filter bar and the results
    expect(b.compareDocumentPosition(document.getElementById("mfs-results")!) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("its second line names the five groups, and says which preset is on when the address holds one", async () => {
    expect(presetLine(null, 0)).toBe("Equity, Debt, Index and themes, Hybrid, Mutual Fund Score");
    expect(PRESET_GROUPS.map((g) => g.label)).toEqual(["Equity", "Debt", "Index and themes", "Hybrid", "Mutual Fund Score"]);
    expect(presetLine("Large cap", 2)).toBe("Equity, Debt, Index and themes, Hybrid, Mutual Fund Score · On: Large cap · 2 saved");
  });

  it("Show opens the panel exactly as before (heading, note, five rows, the 11 presets with their titles); a preset still sets its filters; Hide closes it", async () => {
    mount(); await screen.findAllByText("Alpha Mid Cap Fund");
    fireEvent.click(bar()!.querySelector("button")!);
    expect(bar()).toBeNull();
    const panel = document.getElementById("mfs-presets")!;
    expect(panel.classList.contains("mfs-presets")).toBe(true);
    expect(panel.querySelector(".mfs-pl")!.textContent).toBe("Preset screens");
    expect(panel.querySelector(".mfs-pnote")!.textContent).toBe("Presets are plain starting points: they set filters you can change. They describe past figures and do not recommend any fund.");
    expect([...panel.querySelectorAll(".mfs-pg")].map((x) => x.textContent)).toEqual(PRESET_GROUPS.map((g) => g.label));
    expect(panel.querySelectorAll(".mfs-preset")).toHaveLength(11);
    const first = PRESETS.find((p) => !p.gold && !p.off)!;
    const btn = [...panel.querySelectorAll<HTMLButtonElement>(".mfs-preset")].find((x) => x.textContent === first.label)!;
    expect(btn.title).toBe(first.say);
    fireEvent.click(btn);
    expect(where).not.toBe("");   // the preset wrote its filters into the address, as before
    expect(btn.getAttribute("aria-pressed")).toBe("true");
    const hide = screen.getByRole("button", { name: "Hide ▴" });
    expect(hide.getAttribute("aria-expanded")).toBe("true");
    fireEvent.click(hide);
    expect(document.querySelector(".mfs-presets")).toBeNull();
    expect(bar()!.textContent).toContain(`On: ${first.label}`);   // closed again, it says which preset is on
  });

  it("scoped to the screener page; Hide in the questions line's Show colour (a token, both themes)", () => {
    for (const rule of css.split("\n").filter((l) => /^\.[a-z]/.test(l))) expect(rule.startsWith(".mfs-page "), rule).toBe(true);
    expect(css).toMatch(/\.mfs-phide751 \{[^}]*color: var\(--ui-t751-show\)/);
    const tokens = readFileSync(resolve(process.cwd(), "src/styles/ui-tokens.css"), "utf8");
    expect(tokens).toMatch(/:root \{ --ui-t751-show: #0E6471; \}/);
    expect(tokens).toMatch(/:root\[data-theme="dark"\] \{ --ui-t751-show: #7CC7D2; \}/);
  });
});
