// @vitest-environment jsdom
// Task #887 (UPGRADE-PLAN.md L1a, Banks part 3): the bank KPI block on a bank's company page (stock/BankKpis.tsx, lib/bankKpis.ts).
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { readFileSync } from "node:fs";
import { afterEach, describe, expect, it, vi } from "vitest";
import { BankKpis } from "./BankKpis";
import { blanks, counts, day, exchangeLink, figure, source, why, type KpiCell, type KpiCompany } from "../lib/bankKpis";

(globalThis as { ResizeObserver?: unknown }).ResizeObserver ??= class { observe() {} unobserve() {} disconnect() {} };   // HScroll measures its box

const QS = ["Q2 FY27", "Q1 FY27", "Q4 FY26", "Q3 FY26", "Q2 FY26"].map((q, i) => ({ quarter: q, periodEnd: ["2026-09-30", "2026-06-30", "2026-03-31", "2025-12-31", "2025-09-30"][i] }));
const DOC = { kind: "Results filing", filed: "2026-10-18", page: 1, link: "https://nsearchives.nseindia.com/corporate/ABC_Q2.pdf" };
const KPIS = [
  { id: "gnpa", name: "Gross NPA", definition: "Gross NPAs as a % of gross advances.", unit: "%", filedIn: ["Results filing"], howRead: "Bad loans before provisions.", whenNotFiled: "x", requiredByFormat: true },
  { id: "casa", name: "CASA ratio", definition: "CASA share of deposits.", unit: "%", filedIn: ["Investor presentation"], howRead: "Low-cost deposits.", whenNotFiled: "y", requiredByFormat: false },
];
const filled = (v: number, q: string): KpiCell => ({ quarter: q, periodEnd: "", value: v, unit: "%", basis: "standalone", source: "rules", document: DOC, quote: "line" });
const blank = (q: string, reason: KpiCell["reason"], w?: string): KpiCell => ({ quarter: q, periodEnd: "", value: null, reason, why: w });
const REPLY: KpiCompany = {
  symbol: "ABCBANK", industry: "Banks", basicIndustry: "Private Sector Bank", asOf: "2026-12-20", quarters: QS, kpis: KPIS,
  company: { symbol: "ABCBANK", name: "ABC Bank", filled: 3, kpis: {
    gnpa: [filled(1.24, "Q2 FY27"), filled(1.33, "Q1 FY27"), blank("Q4 FY26", "no_document"), blank("Q3 FY26", "no_document"), filled(1.36, "Q2 FY26")],
    casa: QS.map((q, i) => blank(q.quarter, "not_kept", i === 0 ? "CASA ratio is printed in the investor presentation; FinLit keeps only the results filing." : undefined)),
  } },
};

function serve(reply: unknown, status = 200) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => ({ ok: status < 400, status, headers: new Headers(), json: async () => reply, text: async () => JSON.stringify(reply) }) as Response);
}
const mount = () => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><BankKpis symbol="ABCBANK" /></QueryClientProvider>);
afterEach(() => { cleanup(); vi.restoreAllMocks(); });

describe("bank KPI helpers", () => {
  it("a figure as printed, its source with page, date and basis, and only exchange links", () => {
    expect(figure(filled(1.2, "q"))).toBe("1.2%");
    expect(figure(filled(-0.125, "q"))).toBe("-0.13%");
    expect(figure(blank("q", "due"))).toBe("–");
    expect(source(filled(1, "q"))).toBe("Results filing, 18 Oct 2026, page 1 (standalone)");
    expect(day("2026-03-31")).toBe("31 Mar 2026");
    expect(exchangeLink(filled(1, "q"))).toBe(DOC.link);
    expect(exchangeLink({ ...filled(1, "q"), document: { ...DOC, link: "https://evil.example/x.pdf" } })).toBeNull();
    expect(why(blank("q", "not_read"))).toBe("Filing kept, not read yet");
    expect(why(blank("q", "due", "Due by 14 Feb 2027"))).toBe("Due by 14 Feb 2027");
  });
  it("counts and the newest quarter's blanks", () => {
    const n = counts(REPLY);
    expect(n.filled).toBe(3);
    expect(n.cells).toBe(10);
    expect(n.by).toEqual([["Printed in a document not kept", 5], ["No filing kept for this quarter", 2]]);
    expect(blanks(REPLY)).toEqual([{ kpi: "CASA ratio", why: "CASA ratio is printed in the investor presentation; FinLit keeps only the results filing." }]);
  });
});

describe("bank KPI card", () => {
  it("the quarters that have a figure, each figure linked to its filing, each blank a dash that says why, never 0.00", async () => {
    serve(REPLY);
    mount();
    await screen.findByText("Bank KPIs from its filings");
    expect(screen.getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["KPI", "Q2 FY27", "Q1 FY27", "Q2 FY26"]);   // 25 Dec 2026: a quarter with no figure at all is named under the table, not drawn as an empty column
    const a = screen.getByRole("link", { name: /1.24%/ });
    expect(a.getAttribute("href")).toBe(DOC.link);
    expect(a.getAttribute("title")).toBe("Results filing, 18 Oct 2026, page 1 (standalone)");
    expect(screen.getByText("3 of 10 filed")).toBeTruthy();
    expect(screen.queryAllByLabelText(/^No figure:/)).toHaveLength(0);       // the ones without a figure are named with their reason below
    for (const td of Array.from(document.querySelectorAll(".bkk-t td"))) expect(td.textContent).not.toMatch(/0\.00/);     // a blank is a dash, never 0.00
    fireEvent.click(screen.getByText(/Why some cells are blank/));
    expect(screen.getByText(/printed in the investor presentation/)).toBeTruthy();
    expect(screen.getByText(/not a recommendation/)).toBeTruthy();
  });
  it("no card for a company outside the registry, and a failed load can be asked again", async () => {
    serve({ symbol: "ABCBANK", industry: null, why: "not covered" });
    const { container } = mount();
    await waitFor(() => expect(container.querySelector(".skeleton")).toBeNull());
    expect(container.querySelector(".bkk")).toBeNull();
    cleanup();
    vi.restoreAllMocks();
    serve({ detail: "boom" }, 500);
    mount();
    await screen.findByText(/could not load just now/, {}, { timeout: 5000 });     // after its one retry
    expect(screen.getByRole("button", { name: "Try again" })).toBeTruthy();
  });
  it("the page draws it only for a bank, and its styles are scoped", () => {
    const page = readFileSync("src/stock/StockPage.tsx", "utf8");
    expect(page).toMatch(/s\.dataQuality\.isBank && <ErrorBoundary section="Bank KPIs"><BankKpis symbol=\{symbol\} \/>/);
    const css = readFileSync("src/styles/bank-kpis.css", "utf8");
    for (const rule of css.split("}").map((r) => r.trim()).filter((r) => r && !r.startsWith("/*"))) expect(rule.replace(/\/\*[\s\S]*?\*\//g, "").trim().startsWith(".bkk")).toBe(true);
  });
});
