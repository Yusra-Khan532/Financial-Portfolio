// @vitest-environment jsdom
// Task #660 part T, Reverse valuation and DCF rows: 19-g5 (an allowed but unusual value is named on its field whatever the solver finds; the solver's
// text uses the true minus), 19-if3 (one (i) per term: the result tiles and the footer no longer repeat the fields' and the company card's), 19-ph4
// (phone: Save & export as small cards), and the DCF upgrade (a multiplier in words, never 40 digits) with 19-6 / 19-ph1 (DCF phone CSS).
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import { InfoProvider } from "../components/Info";

const st = vi.hoisted(() => ({ fin: null as unknown }));
vi.mock("../lib/ui", () => ({ useUI: () => ({ has: () => true, upgrade: vi.fn(), toast: vi.fn() }), TIER: { gold: { n: "Gold" } } }));
vi.mock("../components/Gate", () => ({ Gate: ({ children }: { children: React.ReactNode }) => <>{children}</>, TierChip: () => null, usePlanLocked: () => false }));
vi.mock("../components/PageHeader", () => ({ PageHeader: () => <header /> }));
vi.mock("../components/SearchFilters", () => ({
  SearchFilters: () => null, FilterNote: () => null,
  useIndexFilter: () => ({ idx: { data: {} }, search: () => [], facets: [], filter: {}, setFilter: () => {}, count: 0, on: false, hidden: () => 0 }),
}));
vi.mock("../lib/api", async (orig) => ({
  ...(await orig<typeof import("../lib/api")>()),
  apiGet: async () => ({ symbol: "ABC", name: "ABC Ltd", sector: "IT", price: 100, priceAsOf: "2026-11-10", marketCap: 5000, shares: { diluted: 50, implied: 50 }, netDebt: { value: 500, period: "FY26" } }),
  useSection: () => ({ data: st.fin, isFetching: false }),
}));
import { ReverseValuationPage, softNote } from "./ReverseValuation";
import { solve, type RvInputs } from "../lib/reverseVal";
import { timesText, warnings, compute, type DcfInputs } from "../lib/dcf";

afterEach(cleanup);
const years = (n: number) => Array.from({ length: n }, (_, i) => `FY${20 + i}`);
st.fin = { yearly: { pl: { unit: "Cr", period: "year", periods: years(6), periodEnds: [], rows: { revenue: [600, 700, 820, 950, 1100, 1250], operating_profit: [100, 125, 150, 175, 205, 240] } } } };
const open = async () => {
  render(<QueryClientProvider client={new QueryClient()}><InfoProvider><MemoryRouter initialEntries={["/reverse-valuation?sym=ABC"]}><ReverseValuationPage /></MemoryRouter></InfoProvider></QueryClientProvider>);
  await waitFor(() => expect(screen.getByRole("heading", { name: "Miss scenarios" })).toBeTruthy());
};
const box = (name: RegExp) => screen.getByRole("textbox", { name }) as HTMLInputElement;
const rvCss = readFileSync(join(process.cwd(), "src/styles/reverse.css"), "utf8");
const dcfCss = readFileSync(join(process.cwd(), "src/styles/dcf-redesign.css"), "utf8");
const BASE: RvInputs = { rev0: 1250, margin0: 19.2, marginN: 19, g: 12, exitMultiple: 12, r: 12, years: 10, taxPct: 25, depPct: 3, capexPct: 4, nwcPct: 10, terminal: "multiple", termG: 5, growthPath: "steady", marginPath: "straight", netDebt: 500, marketCap: 5000, shares: 50 };
const labels = () => [...document.querySelectorAll(".rv button.info")].map((b) => b.getAttribute("aria-label"));

describe("task #660 T 19-g5: reverse valuation names an unusual value on its field, solved or not", () => {
  it("the audit's case: an exit multiple of 99,999,999,999 is named on the field even when no growth justifies the price", async () => {
    await open();
    fireEvent.change(box(/^Exit multiple/), { target: { value: "99999999999" } });
    await waitFor(() => expect(document.querySelector(".rv-soft")?.textContent).toBe("Unusual: above what almost every listed company trades at (40x EBITDA)."));
    expect(box(/^Exit multiple/).getAttribute("aria-describedby")).toContain(document.querySelector(".rv-soft")!.id);
  });
  it("each limit matches the 'Worth a second look' list; ordinary values say nothing", () => {
    expect(softNote("g", "31")).toMatch(/^Unusual: more than 30% a year/);
    expect(softNote("marginN", "61")).toMatch(/^Unusual:/);
    expect(softNote("r", "7")).toMatch(/below what Indian equities usually need/);
    expect(softNote("r", "26")).toMatch(/very high/);
    for (const [k, v] of [["g", "12"], ["marginN", "19"], ["exitMultiple", "12"], ["r", "12"], ["r", "abc"]] as const) expect(softNote(k, v)).toBeUndefined();
  });
  it("the solver's 'no answer' text uses the true minus (−30), never a hyphen", () => {
    const r = solve({ ...BASE, exitMultiple: 99999999999 }, "growth");
    expect(r.value).toBeNull();
    expect(r.why).toMatch(/between −\d+ and \d+%/);
    expect(r.why).not.toMatch(/ -\d/);
  });
});

describe("task #660 T 19-if3: one (i) per term", () => {
  it("in growth mode no term has two (i) on the page (before: margin, exit multiple, discount rate, window, enterprise value twice each)", async () => {
    await open();
    const l = labels();
    const dup = l.filter((x, i) => l.indexOf(x) !== i);
    expect(dup).toEqual([]);
    expect(document.querySelectorAll(".rv-tiles .info")).toHaveLength(0);
    expect(document.querySelectorAll(".rv-foot .info")).toHaveLength(1);   // intrinsic value only; enterprise value's (i) is on the company card
  });
});

describe("task #660 T 19-ph4: Save & export on a phone", () => {
  it("each input is a small card (label and value, the source under them), so the table no longer runs 902 px wide", () => {
    expect(rvCss).toMatch(/@media \(max-width: 720px\) \{[^@]*\.rv \.rv-dr \.tw tr \{ display: grid; grid-template-columns: minmax\(0, 1fr\) auto;/);
    expect(rvCss).toMatch(/\.rv \.rv-dr \.tw td:nth-child\(3\) \{ grid-column: 1 \/ -1;/);
  });
});

describe("task #660 T DCF: the multiplier in words (upgrade) and the phone rows 19-6 / 19-ph1", () => {
  it("a 30%+ growth note never prints a 40-digit multiplier", () => {
    expect(timesText(3.71293)).toBe("3.7×");
    expect(timesText(1234567)).toBe("12.35 lakh times");
    expect(timesText(1e40)).toBe("more than a lakh crore times");
    expect(timesText(Infinity)).toBe("more than a lakh crore times");
  });
  it("the warning uses it", () => {
    const i: DcfInputs = { fcf0: 100, r: 12, g1: 99999, g2: 10, gT: 5, marketCap: 10000, price: 100, netDebt: 0, mos: 0 };
    const w = warnings(i, compute(i)).map((x) => x.text);
    const t = w.find((x) => x.includes("FCF multiplies by"))!;
    expect(t).toMatch(/FCF multiplies by more than a lakh crore times;/);
    expect(t).not.toMatch(/\d{13,}|\d(,\d{2,3}){6,}/);
  });
  it("phone: % presets keep their look with a 44 px tap area, the tabs sit in one row, the tables keep their first column", () => {
    const ph = dcfCss.slice(dcfCss.lastIndexOf("@media (max-width:720px){"));
    expect(ph).toContain(".dcx .dcx-pre button::after{content:\"\";position:absolute;inset:-10px -2px}");
    expect(ph).toContain(".dcx .dcx-tw .dcx-t th:first-child,.dcx .dcx-tw .dcx-t td:first-child{position:sticky!important;left:0;");
  });
});
