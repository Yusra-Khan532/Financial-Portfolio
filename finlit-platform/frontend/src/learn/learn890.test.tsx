// @vitest-environment jsdom
// Task #890 (FinLit AI A14, step a): a deep report's charts. Each one shows its figures as a table, its source and its date; a chart the server
// could not build shows its reason in its place; a locked section never shows one (the server sends none, and the page draws only what it got).
import { cleanup, render, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { DocView } from "./LearnDoc";
import { ReportCharts, type ReportChart } from "./ReportCharts";
import type { DocPayload, DocSection } from "./learnApi";

afterEach(cleanup);
const wrap = (ui: React.ReactNode) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);

const Q: ReportChart = {
  id: "quarters", kind: "bar", title: "Five quarters of revenue and net profit", unit: "₹ Cr", x: ["Sep 2025", "Dec 2025", "Mar 2026", "Jun 2026", "Sep 2026"],
  series: [{ name: "Revenue", values: [102262.1, 111587.7, 129547.7, 121841, 119843.4] }, { name: "Net profit", values: [5996.4, 4828.7, 9855.6, 7424.3, 2391.8] }],
  source: "FinLit data: each company's quarterly results as filed with the exchanges", asOf: "2026-12-18", note: "The sum of the 22 largest companies.",
  table: { head: ["Quarter ended", "Revenue", "Net profit"], rows: [] },
};
const S: ReportChart = {
  id: "shares", kind: "share", title: "Share of the industry's market value", unit: "%", x: ["UltraTech Cement Ltd", "Ambuja Cements Ltd", "Other companies (20)"],
  series: [{ name: "Share of market value", values: [45.2, 14.1, 40.7] }, { name: "Market value (₹ Cr)", values: [350000, 109000, 315000] }],
  source: "FinLit data (the screener's figures, from NSE closing prices and filings)", asOf: "2026-12-18", note: "22 companies.",
};

describe("deep report charts (task #890)", () => {
  it("a bar chart shows its figures as a table, its source and its date, and is labelled for screen readers", () => {
    const { container } = render(<ReportCharts charts={[Q]} />);
    const fig = container.querySelector("figure")!;
    expect(fig.getAttribute("aria-label")).toBe(Q.title);
    expect(container.querySelector("svg[role=img]")!.getAttribute("aria-label")).toMatch(/Revenue: .*Sep 2026/);
    const table = fig.querySelector("details table")!;
    expect(within(table as HTMLElement).getByText("Quarter ended")).toBeTruthy();
    expect(table.querySelectorAll("tbody tr")).toHaveLength(5);
    expect(table.textContent).toContain("₹1,19,843.4 Cr");
    const src = fig.querySelector(".achart-src")!.textContent!;
    expect(src).toContain("Source: FinLit data");
    expect(src).toMatch(/as of 18 Dec 2026/);
    expect(src).toContain("Drawn by FinLit from the same figures as this report");
    expect(src).not.toContain("for this answer");
  });
  it("the share chart is a list of labelled bars with every figure written, its table, source and date", () => {
    const { container } = render(<ReportCharts charts={[S]} />);
    const rows = [...container.querySelectorAll(".lkc-bars li")];
    expect(rows.map((r) => r.textContent)).toEqual(["UltraTech Cement Ltd45.2%", "Ambuja Cements Ltd14.1%", "Other companies (20)40.7%"]);
    expect(rows[2].className).toBe("is-other");
    expect((rows[0].querySelector(".lkc-fill") as HTMLElement).style.width).toBe("100%");
    const table = container.querySelector("details table")!;
    expect(table.textContent).toContain("₹3,50,000 Cr");
    expect(container.querySelector(".achart-src")!.textContent).toMatch(/prices of 18 Dec 2026/);
  });
  it("a KPI trend lists where its newest figures come from, each linked to its filing page", () => {
    const K: ReportChart = { ...Q, id: "kpi", kind: "line", title: "Gross NPA, five quarters", unit: "%",
      series: [{ name: "HDFC Bank Ltd", values: [1.33, 1.4, 1.42, 1.3, 1.24] }],
      links: [{ label: "HDFC Bank Ltd, results for Jul–Sep 2026, 18 Oct 2026, page 9", href: "https://www.bseindia.com/x.pdf#page=9" },
        { label: "ICICI Bank Ltd, results for Jul–Sep 2026, 18 Oct 2026", href: "https://www.bseindia.com/y.pdf" }] };
    const { container } = render(<ReportCharts charts={[K]} />);
    const items = [...container.querySelectorAll(".lkc-links li")];
    expect(items.map((li) => li.textContent)).toEqual(["HDFC Bank Ltd, results for Jul–Sep 2026, 18 Oct 2026, page 9 · open that page",
      "ICICI Bank Ltd, results for Jul–Sep 2026, 18 Oct 2026 · open the document"]);
    const a = items[0].querySelector("a")!;
    expect(a.getAttribute("href")).toBe("https://www.bseindia.com/x.pdf#page=9");
    expect(a.getAttribute("rel")).toBe("noopener noreferrer");
  });
  it("a chart that could not be built shows its reason in its place", () => {
    const { container } = render(<ReportCharts notes={["Five quarters of margins: a bank's operating margin is measured against its total income."]} />);
    expect(container.querySelector(".lkc-why")!.textContent).toMatch(/total income/);
  });
  it("draws nothing when the section has no chart", () => {
    const { container } = render(<ReportCharts />);
    expect(container.innerHTML).toBe("");
  });
  it("the Full report draws a section's charts inside that section, and none in a locked one", () => {
    const sec = (no: number, key: string, o: Partial<DocSection> = {}): DocSection => ({ no, key, title: key, access: "paid", lead: "Lead.", locked: false, body_html: "<p>Text</p>", ...o });
    const d: DocPayload = {
      doc_id: "A-I-construction-materials--cement-cement-products", title: "Cement", eb: "Industry · Deep report", sub: null, meta: null, type: "full", plan: "gold", ai_on: false,
      last_visit: null, view: "full", to: "/learn/x", slug: "/learn/x", level: "industry", family: "A", has_full: true, as_of: "2026-12-18", refresh: null,
      reading: { minutes: 30, answers_minutes: 3, sections: 3, table_rows: 0 }, questions: [], related: [], breadcrumb: [], signed_in: true, following: false,
      disclaimer: "Information only, not investment advice.",
      sections: [sec(1, "quarter", { charts: [Q] }), sec(2, "peer", { charts: [S] }), sec(3, "val", { locked: true, body_html: undefined, opens_on: "Gold" })],
    };
    const { container } = wrap(<DocView doc={d} />);
    expect(container.querySelector("#quarter .lkc-set figure")!.getAttribute("aria-label")).toBe(Q.title);
    expect(container.querySelector("#peer .lkc-share")).toBeTruthy();
    expect(container.querySelector("#val .lkc-set")).toBeNull();
  });
});
