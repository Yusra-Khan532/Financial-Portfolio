// @vitest-environment jsdom
// Task #890 (FinLit AI A14, step b): the Key highlights box. It shows the server's figures as given, each with its label and period, and its
// sources; with no box (another doc, or too few figures) nothing is drawn.
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { DocView } from "./LearnDoc";
import { HighlightsBox, type Highlights } from "./Highlights";
import type { DocPayload } from "./learnApi";

afterEach(cleanup);
const SRC = "FinLit data: each company's quarterly results as filed with the exchanges (consolidated where filed)";
const BOX: Highlights = { as_of: "2026-12-17", items: [
  { key: "size", label: "Listed companies and their market value", value: "41 companies, ₹61,61,308 Cr", period: "Prices of 17 Dec 2026", source: "FinLit data (the screener's figures)" },
  { key: "top5", label: "Share of that value with the five largest", value: "73.1%", period: "Prices of 17 Dec 2026", source: "FinLit data (the screener's figures)" },
  { key: "revenue", label: "Interest earned in the latest quarter", value: "₹6,27,938 Cr, +12.1% on a year earlier", period: "Jul–Sep 2026, the 24 largest with five quarters of results", source: SRC },
  { key: "profit", label: "Net profit in the latest quarter", value: "₹1,22,534 Cr, +22.0% on a year earlier", period: "Jul–Sep 2026, the 24 largest with five quarters of results", source: SRC },
  { key: "pe", label: "Median P/E", value: "9.4×", period: "Prices of 17 Dec 2026, 32 companies", source: "FinLit data (the screener's figures)" },
] };

describe("Key highlights box (task #890 step b)", () => {
  it("lists every figure with its label and period, under a heading, with its sources", () => {
    const { container, getByRole } = render(<HighlightsBox box={BOX} />);
    const box = getByRole("region", { name: /Key highlights in figures/ });
    expect(box.textContent).toContain("prices of 17 Dec 2026");
    const items = [...container.querySelectorAll(".lkh-item")];
    expect(items).toHaveLength(5);
    expect(items[2].querySelector("dt")!.textContent).toBe("Interest earned in the latest quarter");
    expect(items[2].querySelector(".lkh-v")!.textContent).toBe("₹6,27,938 Cr, +12.1% on a year earlier");
    expect(items[2].querySelector(".lkh-p")!.textContent).toBe("Jul–Sep 2026, the 24 largest with five quarters of results");
    const src = container.querySelector(".lkh-src")!.textContent!;
    expect(src).toContain("no figure is written by a model");
    expect(src.split(SRC)).toHaveLength(2);         // each source named once
  });
  it("draws nothing without a box", () => {
    expect(render(<HighlightsBox box={null} />).container.innerHTML).toBe("");
    expect(render(<HighlightsBox box={{ items: [], as_of: null }} />).container.innerHTML).toBe("");
  });
  it("sits at the top of the doc, before the sections", () => {
    const d: DocPayload = {
      doc_id: "A-I-financial-services--banks", title: "Banks", eb: "Industry · Deep report", sub: null, meta: null, type: "full", plan: "out", ai_on: false, last_visit: null,
      view: "quick", to: "/learn/x", slug: "/learn/x", level: "industry", family: "A", has_full: true, as_of: "2026-12-17", refresh: null,
      reading: { minutes: 10, answers_minutes: 2, sections: 1, table_rows: 0 }, questions: [], related: [], breadcrumb: [], signed_in: false, following: false,
      disclaimer: "Information only, not investment advice.", highlights: BOX,
      sections: [{ no: 1, key: "key", title: "Key highlights", access: "free", lead: "Lead.", locked: false, body_html: "<p>Text</p>" }],
    };
    const { container } = render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><DocView doc={d} /></MemoryRouter></QueryClientProvider>);
    const box = container.querySelector(".lkh")!, secs = container.querySelector(".lk-secs")!;
    expect(box.compareDocumentPosition(secs) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});
