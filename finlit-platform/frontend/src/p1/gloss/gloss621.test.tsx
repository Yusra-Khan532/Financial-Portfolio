// @vitest-environment jsdom
// Task #621, pack 06 (Glossary parts): Where to find it on FinLit and Worked example on a term card, after How FinLit measures it; hidden when
// empty or when the p1_gloss switch is off; the Company report link opens the company read last (TCS when none) on the ratio's row.
import { tagShows } from "../../components/NewTag";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";

let flag = true;
vi.mock("../../lib/features", () => ({ useFeature: () => flag }));
import { GlossParts, EXAMPLE_NOTE, lastCompany } from "./GlossParts";
import { TERMS } from "../../lib/glossary";
import { ratioAnchor } from "../../stock/Sections3";

const term = (id: string) => TERMS.find((t) => t.id === id)!;
const draw = (id: string) => render(<MemoryRouter><GlossParts t={term(id)} /></MemoryRouter>);

beforeEach(() => { flag = true; localStorage.clear(); });
afterEach(cleanup);

describe("the two parts", () => {
  it("ROE: three places with links and five steps, both results and why they differ, the made-up-numbers note", () => {
    draw("return-on-equity-roe");
    const where = screen.getByRole("region", { name: "Where to find it on FinLit" });
    const links = within(where).getAllByRole("link");
    expect(links.map((a) => a.getAttribute("href"))).toEqual(["/stocks/TCS#ratios-roe", "/query-builder?q=ROE%20%3E%2015", "/compare"]);
    expect(links[0].textContent).toMatch(/^Open TCS/);
    expect(within(where).getByText("ROE > 15").tagName).toBe("CODE");
    const ex = screen.getByRole("region", { name: "Worked example" });
    expect(within(ex).getAllByRole("listitem")).toHaveLength(5);
    expect([...ex.querySelectorAll("b")].map((b) => b.textContent)).toEqual(["12.0%", "10.9%"]);
    expect(ex.textContent).toContain("The two differ because equity grew during the year.");
    expect(ex.textContent).toContain(EXAMPLE_NOTE);
    expect(screen.queryAllByText("New")).toHaveLength(tagShows("glossaryParts") ? 2 : 0);   // task #660 (27 Dec 2026, C10): the tag goes by itself after 14 days
  });
  it("the switch off: nothing drawn", () => {
    flag = false;
    const { container } = draw("return-on-equity-roe");
    expect(container.innerHTML).toBe("");
  });
  it("a term without the fields: nothing drawn (an empty part hides)", () => {
    const bare = TERMS.find((t) => !t.where && !t.example)!;
    const { container } = render(<MemoryRouter><GlossParts t={bare} /></MemoryRouter>);
    expect(container.innerHTML).toBe("");
  });
  it("only one field: only that part", () => {
    render(<MemoryRouter><GlossParts t={{ ...term("return-on-equity-roe"), example: undefined }} /></MemoryRouter>);
    expect(screen.getByRole("region", { name: "Where to find it on FinLit" })).toBeTruthy();
    expect(screen.queryByRole("region", { name: "Worked example" })).toBeNull();
  });
  it("the report link follows the company read last in this browser", () => {
    localStorage.setItem("finlit.recent-visits", JSON.stringify([{ k: "mf", id: "120503", name: "A fund", at: 2 }, { k: "stock", id: "INFY", name: "Infosys", at: 1 }]));
    draw("price-to-earnings-ratio-p-e");
    const a = screen.getAllByRole("link")[0];
    expect(a.getAttribute("href")).toBe("/stocks/INFY#ratios-pe");
    expect(a.textContent).toMatch(/^Open INFY/);
    expect(lastCompany([])).toEqual({ symbol: "TCS", name: "TCS" });
  });
});

describe("the company report's rows carry the pack's anchors", () => {
  it("ratios-pe, -peg, -roe, -roce, -de, -icr; other ratios by key", () => {
    expect(["pe", "peg", "roe", "roce", "debt_to_equity", "interest_coverage", "ev_ebitda"].map(ratioAnchor))
      .toEqual(["ratios-pe", "ratios-peg", "ratios-roe", "ratios-roce", "ratios-de", "ratios-icr", "ratios-ev-ebitda"]);
    const src = readFileSync(resolve(__dirname, "../../stock/Sections3.tsx"), "utf8");
    expect(src).toMatch(/<div className="mrow" key=\{k\} id=\{ratioAnchor\(k\)\}>/);
    expect(readFileSync(resolve(__dirname, "../../stock/StockPage.tsx"), "utf8")).toMatch(/\^ratios-\[a-z0-9-\]\+\$/);
  });
  it("every report link in the glossary names a row the report draws", () => {
    const rows = new Set(["pe", "pb", "ev_ebitda", "roe", "roce", "debt_to_equity", "interest_coverage", "current_ratio", "net_margin", "operating_margin", "dividend_yield", "dividend_payout", "revenue_cagr_5y"].map(ratioAnchor));
    const hrefs = TERMS.flatMap((t) => (t.where ?? []).map((w) => w.href)).filter((h) => h.startsWith("/stocks/"));
    expect(hrefs.length).toBeGreaterThan(10);
    for (const h of hrefs) expect(rows.has(h.split("#")[1]), h).toBe(true);
  });
});
