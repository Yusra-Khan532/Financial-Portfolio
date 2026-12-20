// @vitest-environment jsdom
// Task #764 (FinLit AI plan A5), found on the live check of 18 Dec 2026: a deep report's leads carry live-figure marks
// (`<span class="lv" title=...>9.2</span>`). Where a lead is shown as text (a locked section's line, the "Answers only" view) the raw markup
// showed to readers; it must show only the figure. An open section's lead stays HTML, so the figure keeps its source note.
import { cleanup, fireEvent, render } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { DocView, plainText } from "./LearnDoc";
import type { DocPayload, DocSection } from "./learnApi";

afterEach(cleanup);
const wrap = (ui: React.ReactNode) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);
const LV = (v: string) => `<span class="lv" title="FinLit data (the screener&#x27;s figures, from NSE closing prices and filings), 18 Dec 2026">${v}</span>`;
const LEAD = `The median bank trades at ${LV("9.2")}× earnings and ${LV("1.0")}× book.`;
const sec = (no: number, o: Partial<DocSection> = {}): DocSection => ({ no, key: "s" + no, title: "Section " + no, access: "free", lead: LEAD, locked: false, body_html: "<p>Body " + no + "</p>", ...o });
const doc = (sections: DocSection[]): DocPayload => ({
  doc_id: "A-I-financial-services--banks", title: "Banks", eb: "Industry · Deep report", sub: null, meta: null, type: "full", plan: "out", ai_on: false, last_visit: null, view: "full",
  to: "/learn/sectors/financial-services/banks", slug: "/learn/sectors/financial-services/banks", level: "industry", family: "A", has_full: true,
  as_of: "2026-12-16", refresh: "Nightly", reading: { minutes: 30, answers_minutes: 3, sections: 3, table_rows: 0 }, questions: [], related: [], breadcrumb: [{ name: "Learn", to: "/learn" }],
  signed_in: false, following: false, disclaimer: "Information only, not investment advice.", sections,
});
const RAW = /<span|class=|data-lv|&#x27;|title=/;

describe("live-figure marks in a lead never show as markup (task #764 live check)", () => {
  it("a locked section's line shows the figures as text", () => {
    const d = doc([sec(1), sec(2, { access: "paid", locked: true, opens_on: "Gold", body_html: undefined }), sec(3, { access: "paid", locked: true, opens_on: "Gold", body_html: undefined })]);
    const { container } = wrap(<DocView doc={d} />);
    const locked = container.querySelector(".lk-lockgrp")!;
    expect(locked).toBeTruthy();
    expect(locked.textContent).not.toMatch(RAW);
    expect(locked.textContent).toContain("The median bank trades at 9.2× earnings and 1.0× book.");
  });
  it("the Answers only view shows the figures as text", () => {
    const { container, getByRole } = wrap(<DocView doc={doc([sec(1), sec(2), sec(3)])} />);
    fireEvent.click(getByRole("button", { name: /Answers only/ }));
    const leads = [...container.querySelectorAll(".lk-lead.lk-open")];
    expect(leads).toHaveLength(3);
    for (const l of leads) {
      expect(l.textContent).not.toMatch(RAW);
      expect(l.textContent).toBe("The median bank trades at 9.2× earnings and 1.0× book.");
    }
  });
  it("an open section's lead keeps the mark as HTML, so the figure keeps its source note", () => {
    const { container } = wrap(<DocView doc={doc([sec(1), sec(2), sec(3)])} />);
    const lead = container.querySelector("#s1 .lk-lead")!;
    expect(lead.textContent).toBe("The median bank trades at 9.2× earnings and 1.0× book.");
    const mark = lead.querySelector("span.lv");
    expect(mark?.getAttribute("title")).toMatch(/^FinLit data .*18 Dec 2026$/);
  });
  it("plainText keeps only the words", () => {
    expect(plainText(LEAD)).toBe("The median bank trades at 9.2× earnings and 1.0× book.");
    expect(plainText(undefined)).toBeUndefined();
  });
});
