// @vitest-environment jsdom
// Task #499 (developer file 43, Part I): the search box's Pages tab. Between News and Global with a NEW tag; Ctrl K opens All, Ctrl / opens Pages;
// nothing typed: every page under its section's heading, its line as the second line, no PAGE tag, the footer counting the pages (51: task #550's SIP Pulse, task #553's Markets today, task #568's Global Desk sources, task #581's FinLit gauges and task #588's World markets);
// the All tab: a PAGES section (4 suggested pages; while typing up to 6 matches, with the section name and the PAGE tag); "xirr" + Enter opens XIRR calculator.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { SearchIndex } from "../../lib/api";

const INDEX: SearchIndex = { fields: ["symbol", "name", "bse", "ready", "nse"], rows: [["AAA", "Alpha Infotech Ltd", "1", 0], ["BBB", "Beta Bank Ltd", "2", 0]] };
vi.mock("../../lib/api", async (orig) => ({
  ...(await orig<typeof import("../../lib/api")>()),
  useSearchIndex: () => ({ data: INDEX, isLoading: false, isError: false, isPending: false }),
  useSearchQuotes: () => ({ data: undefined }), useSummary: () => ({ data: undefined }), prefetchStock: () => undefined,
}));
vi.mock("../../lib/screener", () => ({ useUniverse: () => ({ data: undefined }) }));
vi.mock("../../lib/premium", () => ({ useGold: () => false }));
vi.mock("../../lib/mycompanies", async (orig) => ({ ...(await orig<typeof import("../../lib/mycompanies")>()), useMyCompanies: () => MINE }));
const MINE = { symbols: [] as string[] };   // one array, as the real hook memoises it (a new one each render would re-run the visible-rows effect forever)

import { SearchOverlay } from "./SearchOverlay";
import { TABS } from "../../lib/globalSearch";

afterEach(cleanup);
Element.prototype.scrollIntoView = function () { /* jsdom has none */ };
function Where() { return <i data-testid="where">{useLocation().pathname}</i>; }
const open = (startTab: "all" | "pages" = "all") => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter initialEntries={["/dashboard"]}><Where /><Routes><Route path="*" element={<SearchOverlay open onClose={() => undefined} startTab={startTab} />} /></Routes></MemoryRouter></QueryClientProvider>);

describe("search: the Pages tab", () => {
  it("sits between News and Global, with a NEW tag", () => {
    expect(TABS.map((t) => t.label)).toEqual(["All", "Stocks", "Mutual funds", "ETFs", "News", "Pages", "Global"]);
    open();
    expect(screen.getByRole("tab", { name: /Pages/ }).textContent).toBe("PagesNew");
  });
  it("nothing typed: 51 pages (task #484: the XIRR calculator is off the menus; task #535: the News Journal added; task #550: SIP Pulse added; task #553: Markets today added; task #568: Global Desk sources added; task #581: FinLit gauges added; task #588: World markets added) under their section headings, each with its line; no PAGE tag; the footer says 51 pages; its own placeholder", () => {
    const { container } = open("pages");
    expect(screen.getByRole("tab", { name: /Pages/ }).getAttribute("aria-selected")).toBe("true");
    expect((container.querySelector(".gs-q") as HTMLInputElement).placeholder).toBe("Find a page: screener, XIRR, results…");
    const rows = [...container.querySelectorAll(".gs-row.k-page")];
    expect(rows).toHaveLength(54);   // task #640: the three Learn docs rows
    expect(rows.map((r) => r.querySelector(".gs-t")!.textContent)).not.toContain("XIRR calculator");
    expect([...container.querySelectorAll(".gs-h span")].map((h) => h.textContent)).toEqual(["My portfolio & watchlists", "Find stocks", "Analyse a company", "Sectors", "Compare & chart", "Valuation & SIP calculators",
      "Markets & economy", "Results, IPO & news", "Mutual funds & ETFs", "Learn", "Apps & add-ons"]);
    expect(rows[0].querySelector(".gs-t")!.textContent).toBe("All my investments");
    expect(rows[0].querySelector(".gs-sub")!.textContent).toBe("Your shares, mutual funds and ETFs together, looked through to the companies inside");
    expect(container.querySelector(".gs-row.k-page .gs-tag")).toBeNull();
    expect(container.querySelector(".gs-src")!.textContent).toBe("54 pages");
    // the preview: the page's name, section, full line and the gold Open button
    expect(container.querySelector(".gs-pre-page")!.textContent).toBe("All my investmentsMy portfolio & watchlistsYour shares, mutual funds and ETFs together, looked through to the companies insideOpen All my investments →");
  });
  it("typed: the matching pages (name, line or section) and a matching count", () => {
    const { container } = open("pages");
    fireEvent.change(container.querySelector(".gs-q")!, { target: { value: "calculator" } });
    const names = [...container.querySelectorAll(".gs-row.k-page .gs-t")].map((e) => e.textContent);
    expect(names).toContain("XIRR calculator"); expect(names).toContain("SIP calculator");
    expect(container.querySelector(".gs-src")!.textContent).toBe(`${names.length} pages`);
  });
  it("the All tab: four suggested pages with their section and the PAGE tag; 'xirr' puts XIRR calculator first and Enter opens it", () => {
    const { container } = open("all");
    const sec = [...container.querySelectorAll(".gs-sec")].find((s) => s.querySelector(".gs-h span")!.textContent === "Pages")!;
    expect([...sec.querySelectorAll(".gs-t")].map((e) => e.textContent)).toEqual(["MF portfolio", "Company report", "Stock screener", "Results"]);
    expect(sec.querySelector(".gs-sub")!.textContent).toBe("My portfolio & watchlists");
    expect(sec.querySelector(".gs-tag")!.textContent).toBe("Page");
    const q = container.querySelector(".gs-q")!;
    fireEvent.change(q, { target: { value: "xirr" } });
    expect(container.querySelector(".gs-row.on .gs-t")!.textContent).toBe("XIRR calculator");
    fireEvent.keyDown(q, { key: "Enter" });
    expect(screen.getByTestId("where").textContent).toBe("/xirr-calculator");
  });
  it("the All tab shows at most 6 matching pages while typing", () => {
    const { container } = open("all");
    fireEvent.change(container.querySelector(".gs-q")!, { target: { value: "portfolio" } });
    const sec = [...container.querySelectorAll(".gs-sec")].find((s) => s.querySelector(".gs-h span")!.textContent === "Pages")!;
    expect(sec.querySelectorAll(".gs-row").length).toBeLessThanOrEqual(6);
  });
  it("Ctrl K opens All and Ctrl / opens Pages wherever the focus is (the layout's one listener)", () => {
    const layout = readFileSync(join(__dirname, "..", "Layout.tsx"), "utf8");
    expect(layout).toContain('if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openSearch("all"); }');
    expect(layout).toContain('else if ((e.ctrlKey || e.metaKey) && (e.key === "/" || e.code === "Slash")) { e.preventDefault(); openSearch("pages"); }');
  });
});
