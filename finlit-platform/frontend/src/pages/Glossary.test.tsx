// @vitest-environment jsdom
// The Glossary as the pack draws it (board 02): breadcrumb, header with three links, search (Ctrl K), four tiles, three views, topics on the left,
// letters, the letter's rows that open, Other letters, the page's questions and the note under them.
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { afterEach, describe, expect, it, vi } from "vitest";
vi.mock("../lib/title", () => ({ useDocTitle: () => undefined }));
vi.mock("../components/PageFaqs", () => ({ PageFaqs: ({ inline }: { inline?: boolean }) => (inline ? <section aria-label="Questions about this page" /> : null) }));
import { GlossaryPage, PAGE_FW } from "./Glossary";
import "../lib/glossary";   // the whole Glossary is in before the page draws, as App.tsx has it for /glossary (S6, task #666: lib/glossaryStore primeGlossary)

afterEach(cleanup);
const open = (path = "/glossary") => render(<MemoryRouter initialEntries={[path]}><Routes><Route path="/glossary" element={<GlossaryPage />} /><Route path="/glossary/:id" element={<GlossaryPage />} /></Routes></MemoryRouter>);
const rows = () => within(screen.getByRole("region", { name: /^A$|FinLit words|New and updated|Results|Absolute/ }) as HTMLElement);

describe("Glossary, as the pack draws it", () => {
  it("has the breadcrumb, the header, the links, the search box and the four tiles", () => {
    open();
    expect(within(screen.getByRole("navigation", { name: "Breadcrumb" })).getByText("Glossary")).toBeTruthy();
    expect(screen.getByRole("heading", { level: 1, name: "Glossary" })).toBeTruthy();
    expect(screen.getByText("1,297 investing terms in plain words: what each means, why it matters, how to use it, and its formula.")).toBeTruthy();   // one line (founder, 22 Nov 2026)
    for (const l of ["FAQs →", "Company report →"]) expect(screen.getByRole("link", { name: l })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Insights & blog →" }).getAttribute("href")).toBe("/blog");   // founder, 6 Dec 2026: always listed, with or without posts
    expect(screen.getByPlaceholderText('Search 1,297 terms, for example "P/E", "Below trend" or "Company size"')).toBeTruthy();
    expect(screen.getByText("Ctrl K")).toBeTruthy();
    const tile = (k: string) => screen.getByText(k, { selector: ".gp-tile > span" }).parentElement!.textContent;
    expect([tile("Terms"), tile("Topics"), tile("New this update"), tile("Rewritten this update")]).toEqual(["Terms1,297from A to Z", "Topics20pick one on the left", "New this update856including the team's 1,000-term glossary", "Rewritten this update58renamed or rewritten"]);
    expect(screen.getByText("For education only; not investment, tax or legal advice.")).toBeTruthy();
    expect(screen.getByText("Definitions are for education only. FinLit Ventures is a technology company and is not registered with SEBI as an investment adviser or research analyst.")).toBeTruthy();
    expect(screen.getByRole("region", { name: "Questions about this page" })).toBeTruthy();
  });
  it("opens on letter A: 68 terms (task #381; Alpha and Annual maintenance contract added 27 Dec 2026), the first one open, ATR marked Updated, the other letters with their counts", () => {
    open();
    expect(screen.getByRole("button", { name: /Browse A to Z/, pressed: true })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 2, name: "A" })).toBeTruthy();
    expect(screen.getByText("68 terms · Select a term to open it")).toBeTruthy();
    const first = screen.getByRole("button", { name: /Absolute and annualised return/ });
    expect(first.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText("50% over five years is about 8.4% a year.")).toBeTruthy();
    // task #660 (35-d4): 50 rows first, then "Show 18 more"
    expect(document.querySelectorAll(".gp-list > li")).toHaveLength(25);   // task #660 (35-d4): a letter shows 25, then "Show 25 more"
    expect(screen.getByText("Showing 25 of 68")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Show 25 more" }));
    expect(screen.getByText("Showing 50 of 68")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Show 18 more" }));
    expect(document.querySelectorAll(".gp-list > li")).toHaveLength(68);
    expect(screen.queryByText(/^Showing \d/)).toBeNull();
    const atr = screen.getByRole("button", { name: /Average true range \(ATR\)/ });
    expect(atr.getAttribute("aria-expanded")).toBe("false"); expect(within(atr).getByText("Updated")).toBeTruthy();
    fireEvent.click(atr);
    expect(atr.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText(/How much it counts stays inside the model\./)).toBeTruthy();
    const other = screen.getByText("Other letters").parentElement as HTMLElement;
    expect(within(other).getByRole("button", { name: "B 71" })).toBeTruthy();
    fireEvent.click(within(other).getByRole("button", { name: "S 123" }));
    expect(screen.getByText("123 terms · Select a term to open it")).toBeTruthy();
  });
  it("lists the topics with their counts, and a topic narrows the letters", () => {
    open();
    const side = screen.getByRole("complementary", { name: "Topics" });
    expect(within(side).getByRole("button", { name: "All topics 1,297", pressed: true })).toBeTruthy();
    expect(within(side).getByRole("button", { name: "Mutual funds, ETFs, bonds and derivatives 108" })).toBeTruthy();
    fireEvent.click(within(side).getByRole("button", { name: "Banks and lenders 88" }));
    expect(screen.getAllByRole("listitem").filter((li) => li.classList.contains("gp-row")).every((li) => li.textContent?.includes("Banks and lenders"))).toBe(true);
  });
  it("FinLit words and New and updated show their own lists", () => {
    open();
    fireEvent.click(within(screen.getByRole("group", { name: "Views" })).getByRole("button", { name: /^FinLit words/ }));
    expect(screen.getByText("35 terms · Select a term to open it")).toBeTruthy();
    fireEvent.click(within(screen.getByRole("group", { name: "Views" })).getByRole("button", { name: /^New and updated/ }));
    expect(screen.getByText("914 terms · Select a term to open it")).toBeTruthy();   // task #381: 812 new and 20 updated join board 03's 7 and 34; task #843: 12 new; 2 and 20 (22 Dec 2026); Target price (23 Dec 2026); 11 for beginners' pairs (26 Dec 2026); 11 names and acronyms, the Loan-to-value merge and 3 rewrites (27 Dec 2026)
    const names = screen.getAllByRole("listitem").filter((li) => li.classList.contains("gp-row")).map((li) => li.querySelector(".gp-badge")?.textContent);
    expect(names).toHaveLength(50);   // task #660 (35-d4): 50 at a time (all 874 drew an 83,448 px page)
    expect(names.every((b) => b === undefined)).toBe(true);   // task #542 item 17: no New tag on a row; this view lists them, new ones first
  });
  it("task #660 (35-d4): New and updated shows 50 at a time, has its own letter bar, and its search looks inside it", () => {
    open();
    fireEvent.click(within(screen.getByRole("group", { name: "Views" })).getByRole("button", { name: /^New and updated/ }));
    const count = () => document.querySelectorAll(".gp-list > li").length;
    expect(count()).toBe(50); expect(screen.getByText("Showing 50 of 914")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Show 50 more" }));
    expect(count()).toBe(100); expect(screen.getByText("Showing 100 of 914")).toBeTruthy();
    // the letter bar: one letter's new and updated terms, again 50 at a time
    const bar = screen.getByRole("group", { name: "Jump to a letter in New and updated" });
    fireEvent.click(within(bar).getByRole("button", { name: "B" }));
    expect(screen.getByRole("heading", { level: 2, name: "New and updated: B" })).toBeTruthy();
    const b = [...document.querySelectorAll(".gp-list > li")].map((li) => li.querySelector("button")?.textContent || "");
    expect(b.length).toBeGreaterThan(0); expect(b.length).toBeLessThanOrEqual(50);
    expect(b.every((t) => /^B/i.test(t.trim()))).toBe(true);
    fireEvent.click(within(bar).getByRole("button", { name: "All" }));
    expect(count()).toBe(50);
    // the search box filters this list (and says so)
    fireEvent.change(screen.getByRole("searchbox", { name: "Search the glossary" }), { target: { value: "revenue" } });
    expect(screen.getByRole("heading", { level: 2, name: "Results for “revenue” in New and updated" })).toBeTruthy();
  });
  it("finds a term from the search box, and Ctrl K puts the cursor there", () => {
    open();
    const box = screen.getByRole("searchbox", { name: "Search the glossary" });
    fireEvent.keyDown(window, { key: "k", ctrlKey: true });
    expect(document.activeElement).toBe(box);
    fireEvent.change(box, { target: { value: "Below trend" } });
    expect(screen.getByRole("heading", { level: 2, name: "Results for “Below trend”" })).toBeTruthy();
    expect(screen.getAllByRole("button", { name: /Industry states \(Below trend/ }).length).toBeGreaterThan(0);
  });
  it("opens one term on its own address", () => {
    open("/glossary/company-size-bands-mega-cap-to-nano-cap");   // a renamed term keeps its old address, so links already shared still open it
    // task #660 (35-1): the term is the page's h1 (it was the h2 under an h1 "Glossary"); the h2 says what follows
    expect(screen.getByRole("heading", { level: 1, name: "Company size (Large, Mid, Small, Micro)" })).toBeTruthy();
    expect(screen.getByRole("heading", { level: 2, name: "Why it matters and how to use it" })).toBeTruthy();
    expect(screen.queryByRole("heading", { level: 1, name: "Glossary" })).toBeNull();
    // task #918: the meaning is right under the name, on the first screen; the glossary's counts are not on this page
    expect(document.querySelector(".gp-head .gp-desc")!.textContent).toMatch(/^FinLit sorts every listed company/);
    expect(screen.getAllByText(/^FinLit sorts every listed company/)).toHaveLength(1);        // said once
    expect(document.querySelector(".gp-row .gp-topic")!.textContent).not.toBe("");
    expect(screen.getByText(/FinLit does not use mega or nano labels\./)).toBeTruthy();
    expect(document.querySelector(".gp-tile")).toBeNull();
    const at = (sel: string) => [...document.querySelectorAll("*")].indexOf(document.querySelector(sel)!);
    expect(at(".gp-main")).toBeLessThan(at(".gp-side"));     // the term comes before the topics and the views
    expect(at(".gp-side")).toBeLessThan(at(".gp-tabs"));
    expect(screen.getByRole("link", { name: "All 1,297 glossary terms" })).toBeTruthy();
  });
});
void rows;

describe("task #660 (35-g1, 35-d5, 35-4)", () => {
  it("35-g1: the chosen letter is kept in the address (?l=C), replaced not pushed, and a link with ?l= opens on it", () => {
    const { unmount } = open("/glossary?l=c");
    expect(screen.getByRole("heading", { level: 2, name: "C" })).toBeTruthy();
    expect(within(screen.getByRole("group", { name: "Letters" })).getByRole("button", { name: "C" }).getAttribute("aria-pressed")).toBe("true");
    unmount();
    let where = "";
    function Spy() { const l = useLocation(); where = l.pathname + l.search; return null; }
    render(<MemoryRouter initialEntries={["/glossary"]}><Routes><Route path="/glossary" element={<><GlossaryPage /><Spy /></>} /></Routes></MemoryRouter>);
    fireEvent.click(within(screen.getByRole("group", { name: "Letters" })).getByRole("button", { name: "D" }));
    expect(where).toBe("/glossary?l=D");
    expect(screen.getByRole("heading", { level: 2, name: "D" })).toBeTruthy();
    fireEvent.click(within(screen.getByRole("group", { name: "Letters" })).getByRole("button", { name: "A" }));
    expect(where).toBe("/glossary");
  });
  it("35-d5: FinLit words shows 12 at a time with the same Show more", () => {
    open();
    fireEvent.click(within(screen.getByRole("group", { name: "Views" })).getByRole("button", { name: /^FinLit words/ }));
    const count = () => document.querySelectorAll(".gp-list > li").length;
    expect(PAGE_FW).toBe(12);
    expect(count()).toBe(12);
    expect(screen.getByText("Showing 12 of 35")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Show 12 more" }));
    expect(count()).toBe(24);
  });
  it("35-4: on a phone the letters keep their 32 px look with a 40 px tap area", () => {
    const css = readFileSync(join(__dirname, "../styles/glossary-pack.css"), "utf8");
    expect(css).toMatch(/@media \(max-width: 640px\) \{\n {2}\.gp-letters button \{ position: relative; \}\n {2}\.gp-letters button::after \{ content: ""; position: absolute; inset: -4px -3px; \}/);
  });
});

describe("founder, 6 Dec 2026: the Glossary's Blog link is always there", () => {
  it("shows \"Insights & blog →\" with a live post and while every post is a draft", async () => {
    const { QueryClient, QueryClientProvider } = await import("@tanstack/react-query");
    const at = (posts: { status: string }[]) => {
      const qc = new QueryClient(); qc.setQueryData(["content"], posts);
      return render(<QueryClientProvider client={qc}><MemoryRouter initialEntries={["/glossary"]}><Routes><Route path="/glossary" element={<GlossaryPage />} /></Routes></MemoryRouter></QueryClientProvider>);
    };
    at([{ status: "PUBLISHED" }]);
    expect(screen.getByRole("link", { name: "Insights & blog →" }).getAttribute("href")).toBe("/blog");
    cleanup();
    at([{ status: "DRAFT" }]);
    expect(screen.getByRole("link", { name: "Insights & blog →" }).getAttribute("href")).toBe("/blog");
  });
});
