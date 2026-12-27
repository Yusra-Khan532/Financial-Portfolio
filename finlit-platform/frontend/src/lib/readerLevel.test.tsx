// @vitest-environment jsdom
// Task #819 (FinLit AI plan D8): reader levels for answers and Learn documents, by code from the same text with FinLit's own Glossary; no model.
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { TERMS } from "./glossary";
import { buildIndex, isReaderLevel, readLevel, saveLevel, termsIn, textOfHtml, wordsAt } from "./readerLevel";
import { AnswerWords } from "../components/ReaderWords";
import { DocView } from "../learn/LearnDoc";
import type { DocPayload, DocSection } from "../learn/learnApi";

afterEach(cleanup);
beforeEach(() => { try { window.localStorage.clear(); } catch { /* none */ } });
const IDX = buildIndex(TERMS);
const ANSWER = "Infosys's operating margin was 21.1% in Q2 FY27 and its ROCE 31%. The P/E is 24.6x, near the 52-week low. HDFC Bank's net interest " +
  "margin and Gross NPA; EPS rose. Sales CAGR 14.6% over 5 years. The price is low and the debt is high.";

describe("the words of a text, from the Glossary", () => {
  it("finds the terms an answer uses, in order, once each, by name, by the name without its bracket, and by acronym", () => {
    expect(termsIn(ANSWER, IDX).map((t) => t.id)).toEqual(["operating-margin-opm", "return-on-capital-employed-roce", "price-to-earnings-ratio-p-e",
      "52-week-high-and-low", "net-interest-margin-nim", "gross-npa", "earnings-per-share-eps", "cagr-compound-annual-growth-rate"]);
  });

  it("never explains an everyday word: 'low', 'high', 'price' or 'debt' alone is not a term", () => {
    expect(termsIn("The price is low and the debt is high; sales and growth were good.", IDX)).toEqual([]);
    expect(IDX.byName.has("low") || IDX.byName.has("price")).toBe(false);
    expect(IDX.acronyms.get("P/E")?.id).toBe("price-to-earnings-ratio-p-e");        // a term's own acronym wins over another term's alias
  });

  it("takes the analysts' marked terms first, and caps the list", () => {
    const { text, marked } = textOfHtml('<p>Makers of <span class="kd-term">CAGR</span> and <span class="kd-term">fibre-cement</span>.</p><script>x</script>');
    expect(marked).toEqual(["CAGR", "fibre-cement"]);
    expect(text).toContain("Makers of CAGR");
    expect(termsIn("ROCE", IDX, marked).map((t) => t.id)[0]).toBe("cagr-compound-annual-growth-rate");
    expect(termsIn(ANSWER, IDX, [], 2)).toHaveLength(2);
  });

  it("shows the plain meaning at every level, and the formula and why it matters only when detailed", () => {
    const t = termsIn("ROCE", IDX);
    const [simple] = wordsAt(t, "simple"), [detailed] = wordsAt(t, "detailed");
    expect(simple.meaning).toBe(t[0].meaning);
    expect(simple.formula).toBeUndefined();
    expect(detailed.formula).toBe(t[0].formula || undefined);
    expect(detailed.why).toBe(t[0].why || undefined);
  });

  it("keeps the reader's level in this browser only, standard when nothing (or something wrong) is kept", () => {
    expect(readLevel()).toBe("standard");
    saveLevel("simple");
    expect(readLevel()).toBe("simple");
    window.localStorage.setItem("finlit:reader-level", "huge");
    expect(readLevel()).toBe("standard");
    expect(isReaderLevel("detailed") && !isReaderLevel("deep")).toBe(true);
  });
});

const wrap = (ui: React.ReactNode) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);
const sec = (no: number, o: Partial<DocSection> = {}): DocSection => ({ no, key: "s" + no, title: "Section " + no, access: "free", lead: "Answer " + no, locked: false, ...o });
const doc = (): DocPayload => ({
  doc_id: "A-B-x", title: "Private Sector Bank", eb: "Sub-industry · Quick view", sub: null, meta: null, type: null, plan: "gold", ai_on: false, last_visit: null,
  view: "quick", to: "/learn/x", slug: "/learn/x", level: "sub", family: "A", has_full: false, as_of: "2026-12-08", refresh: "Nightly",
  reading: { minutes: 3, answers_minutes: 2, sections: 2, table_rows: 0 }, questions: [], related: [], breadcrumb: [{ name: "Learn", to: "/learn" }], signed_in: true,
  following: false, disclaimer: "Information only, not investment advice.",
  sections: [sec(1, { lead: "Private banks earn on their net interest margin.", body_html: '<p>Their <span class="kd-term">Gross NPA</span> fell; the full text.</p>' }),
    sec(2, { lead: "Locked", locked: true, access: "paid", opens_on: "Gold" })],
});

describe("a Learn document at each level", () => {
  it("standard: the page as written, no words box", () => {
    wrap(<DocView doc={doc()} />);
    expect(screen.getByRole("group", { name: "Reading level" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Standard" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByText(/the full text/)).toBeTruthy();
    expect(screen.queryByText(/Words in this section/)).toBeNull();
  });

  it("simple: the one-line answer and its words; the full section one tap away", async () => {
    wrap(<DocView doc={doc()} />);
    fireEvent.click(screen.getByRole("button", { name: "Simple" }));
    expect(screen.queryByText(/the full text/)).toBeNull();
    const box = await screen.findByText(/Words in this section \(2\)/);
    const list = within(box.closest("details")!);
    expect(list.getByRole("link", { name: "Gross NPA" }).getAttribute("href")).toBe("/glossary/gross-npa");
    expect(list.getByRole("link", { name: "Net interest margin (NIM)" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /Read the full section/ }));
    expect(screen.getByText(/the full text/)).toBeTruthy();
    expect(readLevel()).toBe("simple");
  });

  it("detailed: the page as written, and each word with its formula", async () => {
    saveLevel("detailed");
    wrap(<DocView doc={doc()} />);
    expect(screen.getByText(/the full text/)).toBeTruthy();
    await screen.findByText(/Words in this section/);
    expect(screen.getAllByText("Formula").length).toBeGreaterThan(0);
  });
});

describe("under an answer", () => {
  it("lists the words the answer uses, folded at standard and open at simple; nothing when it uses none", async () => {
    const { container } = wrap(<AnswerWords text={ANSWER} />);
    const sum = await screen.findByText("Words in this answer (3)");   // the owner's M9/M10 run (25 Dec 2026): the few it needs, never ten (ReaderWords.neededWords)
    expect((sum.closest("details") as HTMLDetailsElement).open).toBe(false);
    saveLevel("simple");
    await waitFor(() => expect((container.querySelector("details") as HTMLDetailsElement).open).toBe(true));
    cleanup();
    const empty = wrap(<AnswerWords text="The price is low and the debt is high." />);
    await new Promise((r) => setTimeout(r, 20));
    expect(empty.container.querySelector("details")).toBeNull();
  });
});
