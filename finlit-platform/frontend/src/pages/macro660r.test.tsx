// @vitest-environment jsdom
// Task #660 part R, India economy (/macro): 23-i3 (the shared i on "What the reserves are made of"), 23-cr3 (Build your own chart at 1Y works out the
// correlation when one series runs a month ahead), 23-ph1 (phone: 6 indicator tiles then "Show all N indicators"; the topic chips are one sideways row)
// and 23-cr2 (the selected range button is the site's selected colour, black in light).
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Card, Macro, Pt, SeriesOut } from "../lib/macro";
import { InfoProvider } from "../components/Info";

const st = vi.hoisted(() => ({ m: null as unknown }));
vi.mock("../lib/macro", async (orig) => ({ ...(await orig<typeof import("../lib/macro")>()), useMacro: () => ({ data: st.m, isLoading: false, isError: false, error: null }) }));
vi.mock("../lib/macroSectors", async (orig) => ({ ...(await orig<typeof import("../lib/macroSectors")>()), useMacroSectors: () => ({ data: undefined }) }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ toast: vi.fn(), plan: "gold" }) }));
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
import { MacroPage } from "./Macro";

const css = (f: string) => readFileSync(resolve(process.cwd(), "src", f), "utf8");
const monthly = (from: [number, number], n: number, f: (i: number) => number): Pt[] =>
  Array.from({ length: n }, (_, i) => { const k = from[1] - 1 + i; return [`${from[0] + Math.floor(k / 12)}-${String((k % 12) + 1).padStart(2, "0")}-01`, f(i)] as Pt; });
const ser = (label: string, unit: string, points: Pt[]): SeriesOut => ({ label, unit, freq: "M", source: "MoSPI", sourceUrl: null, what: null, note: null, breaks: [], points });
const card = (key: string, label: string): Card => ({ key, label, value: 4.2, unit: "%", date: "2025-11-01", period: "Nov 2025", prev: 4.1, prevPeriod: "Oct 2025", change: 0.1,
  changeUnit: "pts", yearAgo: 5, source: "MoSPI", sourceUrl: null, what: null, spark: monthly([2025, 1], 11, (i) => 4 + i / 10) });
const KEYS = ["cpi", "wpi", "gdp", "iip", "unemployment", "repo", "real_rate", "fx_reserves", "usdinr", "credit"];
const comp = (usd: number) => ({ inr: usd * 85, usd, weekUsd: 120, fyUsd: -300, yearUsd: 900 });
const macro = (): Macro => ({
  updatedAt: "2025-12-17T00:00:00Z", today: "2025-12-17", cards: KEYS.map((k) => card(k, k.toUpperCase())), insights: [],
  targetWatch: { target: 4, band: [2, 6], quarters: [], streak: 0, side: null, lastQuarter: null, rule: "" },
  series: { cpi: ser("CPI inflation", "%", monthly([2023, 1], 35, (i) => 5 + Math.sin(i / 3))), repo: ser("Repo rate", "%", monthly([2023, 1], 36, (i) => 6 + Math.sin(i / 3 + 0.4))) },
  cpiDivisions: [], rates: null, decisions: [], coverage: [], runs: {}, issues: [], sources: [], disclaimer: "Information only.",
  reserves: { reservesAsOf: "2025-12-05", link: "https://rbi.org.in/", reserves: { total: comp(690000), fca: comp(580000), gold: comp(85000), sdr: comp(18000), imf: comp(7000) } },
});
beforeEach(() => { st.m = macro(); vi.stubGlobal("ResizeObserver", class { observe() {} unobserve() {} disconnect() {} }); Element.prototype.scrollIntoView = () => {}; });
afterEach(() => { cleanup(); vi.unstubAllGlobals(); });
const draw = () => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/macro"]}><InfoProvider><MacroPage /></InfoProvider></MemoryRouter></QueryClientProvider>);

describe("task #660 R: India economy", () => {
  it("23-i3: 'What the reserves are made of' carries the shared i with the row's words", () => {
    draw();
    const h = screen.getByRole("heading", { level: 2, name: /^What the reserves are made of/ });
    fireEvent.click(within(h).getByRole("button", { name: "What is Forex reserves components?" }));
    expect(screen.getByRole("tooltip").textContent).toContain("What makes up India's reserves: foreign currency, gold, SDRs, IMF position.");
  });
  it("23-cr3: Build your own chart at 1Y gives a correlation for CPI against the repo rate (repo runs a month ahead)", () => {
    draw();
    const sec = document.getElementById("mcCmp")!.closest("section")!;
    fireEvent.click(within(sec).getByRole("radio", { name: "1Y" }));
    const c = sec.querySelector(".mc-corr")!.textContent!;
    expect(c).not.toContain("Not enough months in common");
    expect(c).toMatch(/[+−]\d\.\d\d/);
  });
  it("23-ph1: a 'Show all N indicators' button under the tiles; the phone sheet shows 6 tiles until it is pressed, and one row of topic chips", () => {
    draw();
    const more = screen.getByRole("button", { name: "Show all 10 indicators" });
    expect(more.getAttribute("aria-controls")).toBe("mc-cards");
    fireEvent.click(more);
    expect(document.getElementById("mc-cards")!.className).toBe("mc-grid all");
    expect(more.textContent).toBe("Show the first 6 only");
    const c = css("styles/macro.css");
    expect(c).toMatch(/\.mc-grid:not\(\.all\) > :nth-child\(n \+ 7\) \{ display: none; \}/);
    expect(c).toMatch(/\.mc-tabs \{ flex-wrap: nowrap; overflow-x: auto;/);
  });
  it("23-cr2: the selected range button uses the site's selected colour", () => {
    expect(css("styles/macro.css")).toMatch(/\.mc-seg button\.on \{ background: var\(--ui-on-bg\); color: var\(--ui-on-fg\);/);
  });
});
