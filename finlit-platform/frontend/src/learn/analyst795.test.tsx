// @vitest-environment jsdom
// Task #795 (FinLit AI plan D12): from reader to analyst. Checked on the real Banks deep report (backend/finlit/learn/data/deep):
//  1. "each deep document with its terms": the terms panel lists every term the report defines.
//  2. "explain this table on every table": every table of every open section gets the button; the explanation names what the table shows, what
//     each column measures (the report's own term), the highest and lowest row of each figure as printed (a total row is never one).
//  3. "a short self-check": 3 to 5 questions from the report's own tables and terms; the right answer is the table's own highest row or the term's
//     own meaning; picking shows right or not and where to read it; the same report always gets the same questions.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { cellNumber, explainTable, readTable, selfCheck, termsOf } from "./analyst";
import { DocView } from "./LearnDoc";
import type { DocPayload, DocSection } from "./learnApi";

const raw = JSON.parse(readFileSync(join(process.cwd(), "../backend/finlit/learn/data/deep/A-I-financial-services--banks.json"), "utf8"));
const doc = (over: Partial<DocPayload> = {}): DocPayload => ({
  doc_id: raw.doc_id, title: raw.title, eb: raw.eb, sub: raw.sub, meta: null, type: "full", plan: "gold", ai_on: true, last_visit: null, view: "full", to: raw.path,
  slug: "banks", level: "industry", family: "sector" as DocPayload["family"], has_full: true, as_of: raw.as_of, refresh: null,
  reading: { minutes: 30, answers_minutes: 3, sections: raw.sections.length, table_rows: 0 }, questions: [], related: [], breadcrumb: [], signed_in: true,
  following: false, disclaimer: "",
  sections: raw.sections.map((s: Record<string, unknown>) => ({ ...s, locked: false })) as DocSection[], ...over });
const wrap = (ui: React.ReactNode) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);
afterEach(() => { cleanup(); try { localStorage.clear(); } catch { /* none */ } });

describe("the helpers", () => {
  it("read the report's terms in the order written", () => {
    const t = termsOf(doc());
    expect(t.length).toBeGreaterThanOrEqual(8);
    expect(t[0]).toEqual({ term: "Net interest income", meaning: "Interest a bank earns on loans and bonds minus the interest it pays on deposits and borrowings." });
    expect(termsOf(doc({ sections: doc().sections.map((s) => ({ ...s, locked: s.key === "gloss" })) })).length).toBe(0);   // a locked section gives none
  });
  it("read printed figures as numbers, and a dash or a word as none", () => {
    expect([cellNumber("40,11,509"), cellNumber("65.1%"), cellNumber("13.2×"), cellNumber("₹1,234 Cr"), cellNumber("−3.2"), cellNumber("(3.2)")]).toEqual([4011509, 65.1, 13.2, 1234, -3.2, -3.2]);
    expect([cellNumber("–"), cellNumber("Private"), cellNumber("")]).toEqual([null, null, null]);
  });
  it("read a table: the highest and lowest row as printed, never the total row", () => {
    const html = (raw.sections as { key: string; body_html: string }[]).find((s) => s.key === "overview")!.body_html;
    const t = new DOMParser().parseFromString(html, "text/html").querySelector("table")!;
    const r = readTable(t, termsOf(doc()));
    expect(r.caption).toBe("The banks by NSE's basic industry, prices of 17 Dec 2026");
    const value = r.columns.find((c) => c.name === "Market value ₹ Cr")!;
    expect(value.high).toEqual({ row: "Private sector banks", value: "40,11,509" });
    expect(value.low).toEqual({ row: "Not classified", value: "64,393" });
    const lines = explainTable(r);
    expect(lines[0]).toMatch(/^“The banks by NSE's basic industry, prices of 17 Dec 2026”: \d+ rows, one per group, with 4 figures for each\.$/);
    expect(lines.some((l) => l.startsWith("Market value ₹ Cr:") && l.includes("Highest Private sector banks (40,11,509), lowest Not classified (64,393)."))).toBe(true);
    expect(lines.join(" ")).not.toMatch(/All banks \(/);
  });
  it("ask 3 to 5 questions from the report itself, the same each time", () => {
    const qs = selfCheck(doc());
    expect(qs.length).toBeGreaterThanOrEqual(3);
    expect(qs.length).toBeLessThanOrEqual(5);
    expect(selfCheck(doc())).toEqual(qs);
    const terms = termsOf(doc());
    for (const q of qs) {
      expect(q.options.length).toBeGreaterThanOrEqual(3);
      expect(q.answer).toBeGreaterThanOrEqual(0);
      expect(new Set(q.options).size).toBe(q.options.length);
      if (q.id.startsWith("term-")) expect(terms.find((t) => q.q.includes(`“${t.term}”`))!.meaning.startsWith(q.options[q.answer].replace(/…$/, ""))).toBe(true);
      expect(doc().sections.some((s) => s.key === q.where.key)).toBe(true);
    }
    expect(selfCheck(doc({ sections: [] }))).toEqual([]);
  });
});

describe("on the page", () => {
  it("shows the terms, an Explain this table button on every table, and the self-check", async () => {
    const { container } = wrap(<DocView doc={doc()} />);
    await act(async () => {});
    const terms = container.querySelector(".la-terms")!;
    expect(terms.querySelector("summary")!.textContent).toMatch(/^The terms in this report \(\d+\)$/);
    const tables = container.querySelectorAll(".lk-body table");
    const buttons = screen.getAllByRole("button", { name: "Explain this table" });
    expect(tables.length).toBeGreaterThanOrEqual(8);
    expect(buttons.length).toBe(Array.from(tables).filter((t) => t.querySelector("tbody tr")).length);
    fireEvent.click(buttons[0]);
    const box = screen.getByRole("region", { name: /^How to read:/ });
    expect(within(box).getAllByRole("listitem").length).toBeGreaterThanOrEqual(2);
    expect(within(box).getByRole("button", { name: "Ask FinLit AI about this table" })).toBeTruthy();
    const check = screen.getByRole("region", { name: "Check what you read" });
    const first = within(check).getAllByRole("group")[0];
    const opts = within(first).getAllByRole("button");
    fireEvent.click(opts[0]);
    expect(within(check).getAllByRole("status")[0].textContent).toMatch(/^(Right\.|Not quite\.) .+Read it in “.+”$/);
    expect(opts.every((b) => (b as HTMLButtonElement).disabled)).toBe(true);
  });
  it("a reader without FinLit AI gets the explanation without the Ask button", async () => {
    wrap(<DocView doc={doc({ ai_on: false })} />);
    await act(async () => {});
    fireEvent.click(screen.getAllByRole("button", { name: "Explain this table" })[0]);
    expect(screen.queryByRole("button", { name: "Ask FinLit AI about this table" })).toBeNull();
  });
});
