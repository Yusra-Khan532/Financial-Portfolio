// @vitest-environment jsdom
// Task #732: the team's calculators QA report (12 Dec 2026), the reverse valuation points Q21 to Q27.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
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
import { ReverseValuationPage } from "./ReverseValuation";
import { validateInputs, type RvInputs } from "../lib/reverseVal";

afterEach(cleanup);
const years = (n: number) => Array.from({ length: n }, (_, i) => `FY${20 + i}`);
st.fin = { yearly: { pl: { unit: "Cr", period: "year", periods: years(6), periodEnds: [], rows: { revenue: [600, 700, 820, 950, 1100, 1250], operating_profit: [100, 125, 150, 175, 205, 240] } } } };
const open = async () => {
  render(<QueryClientProvider client={new QueryClient()}><InfoProvider><MemoryRouter initialEntries={["/reverse-valuation?sym=ABC"]}><ReverseValuationPage /></MemoryRouter></InfoProvider></QueryClientProvider>);
  await waitFor(() => expect(screen.getByRole("heading", { name: "Miss scenarios" })).toBeTruthy());
};
const css = readFileSync(join(process.cwd(), "src/styles/reverse.css"), "utf8");
const box = (name: RegExp) => screen.getByRole("textbox", { name }) as HTMLInputElement;
const BASE: RvInputs = { rev0: 1250, margin0: 19.2, marginN: 19, g: 12, exitMultiple: 12, r: 12, years: 10, taxPct: 25, depPct: 3, capexPct: 4, nwcPct: 10, terminal: "multiple", termG: 5, growthPath: "steady", marginPath: "straight", netDebt: 500, marketCap: 5000, shares: 50 };

describe("task #732, reverse valuation", () => {
  it("Q21: letters in a field are flagged at the field, and the result card names the field and links to it", async () => {
    await open();
    fireEvent.click(screen.getByRole("button", { name: "Margin" }));
    fireEvent.change(box(/^Revenue growth \(CAGR\)/), { target: { value: "abc" } });
    expect(box(/^Revenue growth \(CAGR\)/).getAttribute("aria-invalid")).toBe("true");
    expect(box(/^Revenue growth \(CAGR\)/).closest(".rv-f")!.querySelector(".rv-err")!.textContent).toBe("Enter revenue growth as a number.");
    const card = document.querySelector(".rv-fix") as HTMLElement;
    expect(card.textContent).toBe("Fix this field to see the result:Revenue growth (CAGR): Enter revenue growth as a number.");
    fireEvent.click(within(card).getByRole("button", { name: "Revenue growth (CAGR)" }));
    expect(document.activeElement).toBe(box(/^Revenue growth \(CAGR\)/));
    // in revenue-growth mode, letters in another field say "a number", not "must be above 0%"
    expect(validateInputs({ ...BASE, marginN: NaN }).map((p) => p.text)).toEqual(["Enter the final-year EBITDA margin as a number."]);
    expect(validateInputs({ ...BASE, exitMultiple: NaN, r: NaN }).map((p) => p.text)).toEqual(["Enter the exit multiple as a number.", "Enter the discount rate as a number."]);
  });

  it("Q22: every assumption box, driver box and scenario box has its own name", async () => {
    await open();
    for (const n of [/^Revenue growth \(CAGR\)/, /^EBITDA margin, final year/, /^Exit multiple \(EV\/EBITDA\)/, /^Discount rate \(required return\)/, /^Long-run growth/, /^Revenue, FY25/, /^EBITDA margin today/,
      /^Tax on operating profit/, /^Depreciation, % of revenue/, /^Capital spending, % of revenue/, /^Working capital per ₹ of extra revenue/]) expect(box(n)).toBeTruthy();
    for (const n of ["Change in revenue growth, percentage points", "Change in the final-year EBITDA margin, percentage points", "Change in the exit multiple, per cent", "Change in the discount rate, percentage points"])
      expect(screen.getByRole("textbox", { name: n })).toBeTruthy();
    expect(screen.getAllByRole("combobox").every((c) => (c.getAttribute("aria-label") ?? "") !== "")).toBe(true);
    expect([...document.querySelectorAll(".rv input")].filter((i) => (i as HTMLInputElement).type !== "search" && !i.getAttribute("aria-label") && !i.getAttribute("aria-labelledby"))).toEqual([]);
  });

  it("Q23: out-of-range chances are flagged and kept, a gap that rounds to zero is 0.0% with no colour, the chance boxes line up", async () => {
    await open();
    const ev = document.querySelector(".rv-ev") as HTMLElement;
    const ins = within(ev).getAllByRole("spinbutton") as HTMLInputElement[];
    fireEvent.change(ins[0], { target: { value: "150" } }); fireEvent.change(ins[1], { target: { value: "-20" } }); fireEvent.change(ins[2], { target: { value: "-30" } });
    expect(ins.map((i) => i.value)).toEqual(["150", "-20", "-30"]);
    expect(ins.map((i) => i.getAttribute("aria-invalid"))).toEqual(["true", "true", "true"]);
    expect(ev.querySelector(".rv-tot")!.textContent).toBe("Total —");
    expect(ev.querySelector(".rv-evr > b")!.textContent).toBe("—");
    // all the weight on "assumptions hold": the value is today's price, so the gap is 0.0%, neutral
    fireEvent.change(ins[0], { target: { value: "100" } }); fireEvent.change(ins[1], { target: { value: "0" } }); fireEvent.change(ins[2], { target: { value: "0" } });
    const gap = ev.querySelector(".rv-evr > span:not(.rv-evl)") as HTMLElement;
    expect(gap.textContent).toBe("0.0% against today's price");
    expect(gap.className).toBe("");
    expect(css).toMatch(/\.rv-ev \.rv-wc \.rv-wi \{ align-self: end; \}/);
  });

  it("Q24: a negative answer reads as a shrink, range messages say 'above 0% and up to 100%', unusual values get the DCF's note", async () => {
    expect(validateInputs({ ...BASE, marginN: 0 }).map((p) => p.text)).toEqual(["The EBITDA margin must be above 0% and up to 100%."]);
    expect(validateInputs({ ...BASE, r: 0 }).map((p) => p.text)).toEqual(["The discount rate must be above 0% and below 100%."]);
    await open();
    fireEvent.change(box(/^EBITDA margin, final year/), { target: { value: "100" } });
    fireEvent.change(box(/^Exit multiple/), { target: { value: "1" } });
    fireEvent.change(box(/^Discount rate/), { target: { value: "1" } });
    await waitFor(() => expect(document.querySelector(".rv-head-s")!.textContent).toMatch(/^At this price, revenue can shrink [\d.]+% a year for 10 years/));
    expect(document.querySelector(".rv-warn")!.textContent).toMatch(/A 1\.0% discount rate is below.*A final-year EBITDA margin of 100\.0%/);
    fireEvent.change(box(/^EBITDA margin, final year/), { target: { value: "19" } });
    fireEvent.change(box(/^Discount rate/), { target: { value: "12" } });
    fireEvent.change(box(/^Exit multiple/), { target: { value: "500" } });
    await waitFor(() => expect(document.querySelector(".rv-warn")!.textContent).toMatch(/An exit multiple of 500\.0x EBITDA/));
  });

  it("Q25: the assumptions grow with the page (no inner scrollbar) and the Calculate button is gone", async () => {
    await open();
    expect(screen.queryByRole("button", { name: /Calculate reverse valuation/ })).toBeNull();
    expect(screen.getByRole("button", { name: "Go to the result" }).className).toMatch(/rv-togo/);
    expect(css).toMatch(/\.rv-as \{ position: static; max-height: none; overflow: visible; \}/);
    expect(css).toMatch(/\.rv-togo \{ display: none; \}\n@media \(max-width: 980px\) \{ \.rv-togo \{ display: inline-flex; \} \}/);
    expect(screen.getByRole("button", { name: "Reset" })).toBeTruthy();   // one standard: the same reset label on every page
  });

  it("Q26: the dashed outline in the grid has its legend line", async () => {
    await open();
    expect(document.querySelector(".rv-lg")!.textContent).toMatch(/Dashed outline: where the value first reaches today's price/);
  });

  it("Q27: chances that add to 110 are scaled, with the note (the rule the DCF uses now)", async () => {
    await open();
    const ev = document.querySelector(".rv-ev") as HTMLElement;
    const ins = within(ev).getAllByRole("spinbutton") as HTMLInputElement[];
    fireEvent.change(ins[0], { target: { value: "60" } });
    const vals = [...ev.querySelectorAll(".rv-wv b")].map((b) => Number(b.textContent!.replace(/[₹,]/g, "")));
    const shown = Number(ev.querySelector(".rv-evr > b")!.textContent!.replace(/[₹,]/g, ""));
    expect(Math.abs(shown - (60 * vals[0] + 30 * vals[1] + 20 * vals[2]) / 110)).toBeLessThanOrEqual(1);   // rounded case values: within ₹1
    expect(ev.querySelector(".rv-evr small")!.textContent).toMatch(/, divided by 110\./);
  });
});
