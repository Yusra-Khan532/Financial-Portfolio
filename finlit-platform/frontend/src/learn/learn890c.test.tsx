// @vitest-environment jsdom
// Task #890 (FinLit AI A14, step c): a sourced figure gets a number that links to its source, listed under the section as text: with a link to
// the page when the facts hold the document and page, the document alone without a page, and the source and date as text without a document.
import { cleanup, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { DocView } from "./LearnDoc";
import { collect } from "./FigureSources";
import type { DocPayload } from "./learnApi";

afterEach(cleanup);
const PDF = "https://www.bseindia.com/xml-data/corpfiling/AttachLive/abc.pdf";
const BODY = `<p>Profit was <a class="fsrc" href="${PDF}#page=5" title="HDFC Bank, results for Jul–Sep 2026, 18 Oct 2026, page 5">₹1,22,534 Cr</a>, `
  + `the repo rate <span class="fsrc" title="Reserve Bank of India, monetary policy statement, 4 Dec 2026">6.00%</span>, deposits `
  + `<a class="fsrc" href="${PDF}" title="HDFC Bank, investor presentation, 18 Oct 2026">18.8%</a> and again `
  + `<a class="fsrc" href="${PDF}#page=5" title="HDFC Bank, results for Jul–Sep 2026, 18 Oct 2026, page 5">22.0%</a>.</p>`;

const doc = (body: string): DocPayload => ({
  doc_id: "A-I-financial-services--banks", title: "Banks", eb: "Industry · Deep report", sub: null, meta: null, type: "full", plan: "gold", ai_on: false, last_visit: null,
  view: "full", to: "/learn/x", slug: "/learn/x", level: "industry", family: "A", has_full: true, as_of: "2026-12-17", refresh: null,
  reading: { minutes: 10, answers_minutes: 2, sections: 1, table_rows: 0 }, questions: [], related: [], breadcrumb: [], signed_in: true, following: false,
  disclaimer: "Information only, not investment advice.",
  sections: [{ no: 1, key: "quarter", title: "The latest quarter", access: "paid", lead: "Lead.", locked: false, body_html: body }],
});

describe("figure sources (task #890 step c)", () => {
  it("collects each source once, in the order its figures appear", () => {
    const { list, at } = collect(BODY);
    expect(list.map((s) => s.label)).toEqual(["HDFC Bank, results for Jul–Sep 2026, 18 Oct 2026, page 5", "Reserve Bank of India, monetary policy statement, 4 Dec 2026", "HDFC Bank, investor presentation, 18 Oct 2026"]);
    expect(list.map((s) => s.href)).toEqual([`${PDF}#page=5`, null, PDF]);
    expect(at).toEqual([1, 2, 3, 1]);
  });
  it("numbers each figure and lists the sources under the section, as text with their links", () => {
    const { container } = render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><DocView doc={doc(BODY)} /></MemoryRouter></QueryClientProvider>);
    const nums = [...container.querySelectorAll("#quarter .lkf-n a")];
    expect(nums.map((a) => a.textContent)).toEqual(["1", "2", "3", "1"]);
    expect(nums[0].getAttribute("href")).toBe("#src-quarter-1");
    expect(nums[1].getAttribute("aria-label")).toBe("Source 2: Reserve Bank of India, monetary policy statement, 4 Dec 2026");
    const items = [...container.querySelectorAll("#quarter .lkf-list li")];
    expect(items.map((li) => li.id)).toEqual(["src-quarter-1", "src-quarter-2", "src-quarter-3"]);
    expect(items[0].textContent).toBe("HDFC Bank, results for Jul–Sep 2026, 18 Oct 2026, page 5 · open that page");
    expect(items[0].querySelector("a")!.getAttribute("href")).toBe(`${PDF}#page=5`);
    expect(items[0].querySelector("a")!.getAttribute("rel")).toBe("noopener noreferrer");
    expect(items[1].textContent).toBe("Reserve Bank of India, monetary policy statement, 4 Dec 2026");
    expect(items[1].querySelector("a")).toBeNull();
    expect(items[2].textContent).toContain("open the document");
  });
  it("a section without sourced figures shows no list", () => {
    const { container } = render(<QueryClientProvider client={new QueryClient()}><MemoryRouter><DocView doc={doc("<p>No marks here, 12.1%.</p>")} /></MemoryRouter></QueryClientProvider>);
    expect(container.querySelector(".lkf")).toBeNull();
    expect(container.querySelector(".lkf-n")).toBeNull();
  });
});
