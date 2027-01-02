// @vitest-environment jsdom
// Task #640: FinLit Learn, Phase 1, in the browser: the doc page (spec 6, 6.6, 7a), the hub (spec 7, 7a), the entry points (spec 8) and the helpers.
// The server's rules (what each plan receives, the leak test, the checks) are tested in backend/tests/test_learn_640*.py.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { DocView, plainText } from "./LearnDoc";
import { AZ_FIRST, HubView, PH_FILTER_PHONE, PH_SEARCH_PHONE } from "./LearnHub";
import { DocLine } from "./EntryPoints";
import { PEER_FILTERS, passes } from "./PeerFilters";
import { cleanHtml, runs, sortTable, type DocPayload, type DocSection, type Hub } from "./learnApi";

afterEach(cleanup);
const SRC = join(__dirname, "..");
const wrap = (ui: React.ReactNode) => render(<QueryClientProvider client={new QueryClient()}><MemoryRouter>{ui}</MemoryRouter></QueryClientProvider>);

const sec = (no: number, o: Partial<DocSection> = {}): DocSection => ({ no, key: "s" + no, title: "Section " + no, access: "free", lead: "Answer " + no, locked: false, ask: true, body_html: "<p>Body " + no + "</p>", ...o });
const doc = (o: Partial<DocPayload> = {}): DocPayload => ({
  doc_id: "A-B-x", title: "Private Sector Bank", eb: "Sub-industry · Quick view", sub: "Banks owned mainly by private shareholders.", meta: null, type: null, plan: "out",
  ai_on: false, last_visit: null, view: "quick", to: "/learn/sectors/financial-services/banks/private-sector-bank", slug: "/learn/sectors/financial-services/banks/private-sector-bank",
  level: "sub", family: "A", has_full: true, as_of: "2026-12-08", refresh: "Nightly", reading: { minutes: 3, answers_minutes: 2, sections: 6, table_rows: 0 },
  questions: ["What is a CASA ratio?"], related: [], breadcrumb: [{ name: "Learn", to: "/learn" }], signed_in: false, following: false, disclaimer: "Information only, not investment advice.",
  sections: [sec(1), sec(2, { kind: "changes", data: { rows: [{ doc_id: "A-B-x", doc: "Private Sector Bank", to: "/x", family: "A", date: "2026-12-08", html: "Repo <b>6.00%</b>", importance: 1, new: true }], new: 1, last_visit: "2026-12-01" } }),
    sec(3, { access: "paid", locked: true, opens_on: "Gold", body_html: undefined }), sec(4, { access: "paid", locked: true, opens_on: "Gold", body_html: undefined }),
    sec(5, { writing: true, body_html: "" }), sec(6, { access: "paid", locked: true, opens_on: "Gold", title: "For you", lead: "Sign in to see your holdings, watchlist and funds in this sub-industry, with alerts when it changes.", body_html: undefined })],
  ...o,
});

describe("the doc page (spec 6, 6.6)", () => {
  it("signed out: free sections in full; a run of locked sections is one card with every title and one-line answer, Sign in and See plans", () => {
    const { container } = wrap(<DocView doc={doc()} />);
    const cards = container.querySelectorAll(".lk-lockgrp");
    expect(cards).toHaveLength(2);                       // sections 3-4, then 6 (5 is a free section between them)
    expect(cards[0].querySelector("h2")!.textContent).toBe("2 more sections, with the numbers behind each one");
    expect(cards[1].querySelector("h2")!.textContent).toBe("1 more section, with the numbers behind it");
    expect(within(cards[0] as HTMLElement).getByText("Section 3")).toBeTruthy();
    expect(within(cards[0] as HTMLElement).getByText("Answer 4")).toBeTruthy();
    expect([...cards[0].querySelectorAll("a")].map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["Sign in", "/login"], ["See plans", "/plans"]]);
    expect(container.textContent).toContain("Sign in to see your holdings, watchlist and funds in this sub-industry, with alerts when it changes.");
    expect(container.textContent).toContain("Body 1");
  });
  it("Gold: no grouped card; a locked section (Platinum part) keeps its own place", () => {
    const d = doc({ plan: "gold", signed_in: true, sections: [sec(1), sec(2, { access: "paid" }), sec(3, { access: "paid", locked: true, opens_on: "Platinum", body_html: undefined })] });
    const { container } = wrap(<DocView doc={d} />);
    expect(container.querySelectorAll(".lk-lockgrp")).toHaveLength(0);
    expect(container.querySelector("#s3 .lk-lead")!.textContent).toBe("Answer 3");
    expect(container.querySelector("#s3 .lk-opens")!.textContent).toBe(" Opens on Platinum. See plans");
    expect(container.querySelector("#s3 .lk-html")).toBeNull();
    expect(container.querySelector(".lk-dtype .lk-acc-gold")).toBeNull();      // the Full report's Gold tag shows only below Gold
  });
  it("New marks are relative to the last visit; a section being written says so and shows nothing in its place", () => {
    const { container } = wrap(<DocView doc={doc()} />);
    expect(container.querySelector(".lk-newline")!.textContent).toBe("1 new since your last visit on 1 Dec 2026");
    expect(container.querySelector(".lk-chg .lk-new")!.textContent).toBe("New");
    const w = container.querySelector("#s5")!;
    expect(w.querySelector(".lk-writing")!.textContent).toMatch(/^This section is being written/);
    expect(w.querySelector(".lk-html")).toBeNull();
  });
  it("Answers only keeps every section's title and one-line answer and hides the bodies; the reading times are the server's", () => {
    const { container } = wrap(<DocView doc={doc()} />);
    const b = screen.getByRole("button", { name: /Answers only · 2 min/ });
    expect(container.textContent).toContain("3 min read · 6 sections");
    fireEvent.click(b);
    expect(b.getAttribute("aria-pressed")).toBe("true");
    expect(container.querySelector(".lk-secs.is-skim")).toBeTruthy();
    expect(container.querySelectorAll(".lk-sec.is-skim").length).toBeGreaterThan(0);
    expect(container.textContent).toContain("Answer 1");
  });
  it("the page draws no disclaimer of its own (the site's box under every page holds it, once); FinLit AI is offered only where the plan has it", () => {
    const { container } = wrap(<DocView doc={doc()} />);
    expect(container.textContent).not.toContain("Information only, not investment advice.");
    expect(container.querySelector(".lk-ask")).toBeNull();                 // no section Ask without FinLit AI
    expect(container.textContent).toContain("FinLit AI comes with paid plans");
    cleanup();
    const on = wrap(<DocView doc={doc({ ai_on: true, plan: "gold", signed_in: true })} />).container;
    expect(on.querySelectorAll(".lk-ask").length).toBeGreaterThan(0);
    const src = readFileSync(join(SRC, "lib/pageDisclaimer.ts"), "utf8");
    expect(src).not.toMatch(/\/learn/);                                      // /learn is not taken off the site disclaimer's pages
  });
  it("Full report, Read as (T1-D): a reader folds the sections not tagged for them, each keeps its title and answer, and opens again on a tap", () => {
    const full = doc({ view: "full", plan: "gold", signed_in: true, sections: [
      sec(1, { lenses: ["all", "long", "active", "analyst", "fund", "new"] }), sec(2, { lenses: ["analyst", "fund"] }), sec(3, { lenses: ["long", "new"] }),
      sec(4, { access: "paid", locked: true, opens_on: "Platinum", body_html: undefined, lenses: ["fund"] })] });
    const { container } = wrap(<DocView doc={full} />);
    const row = screen.getByRole("group", { name: "Read as" });
    expect([...row.querySelectorAll("button")].map((b) => b.textContent)).toEqual(["Everyone", "Long-term investor", "Active investor", "Research analyst", "Fund manager", "New to the industry"]);
    expect(container.querySelectorAll(".lk-sec.is-fold")).toHaveLength(0);                 // Everyone: nothing folded
    fireEvent.click(within(row).getByText("Long-term investor"));
    expect(container.querySelector("#s2")!.classList.contains("is-fold")).toBe(true);
    expect(container.querySelector("#s2 .lk-no")!.textContent).toBe("2 of 4 · folded for long-term investor");
    expect(container.querySelector("#s2 .lk-lead")!.textContent).toBe("Answer 2");
    expect(container.querySelector("#s2 .lk-html")).toBeNull();
    expect(container.querySelector("#s3 .lk-html")!.textContent).toBe("Body 3");
    expect(container.querySelector("#s4")!.classList.contains("is-fold")).toBe(false);    // a locked section is never folded: it already shows only its answer
    expect(row.textContent).toContain("Long-term investor: 2 sections open, the other 1 folded.");
    fireEvent.click(within(container.querySelector("#s2") as HTMLElement).getByText("Show this section"));
    expect(container.querySelector("#s2 .lk-html")!.textContent).toBe("Body 2");
    cleanup();
    expect(wrap(<DocView doc={doc({ sections: [sec(1, { lenses: ["long"] })] })} />).container.querySelector(".lk-lens")).toBeNull();   // the Quick view has no Read as row
  });
});

describe("helpers", () => {
  it("runs: consecutive locked sections group only for Signed out and Free", () => {
    const s = [sec(1), sec(2, { locked: true }), sec(3, { locked: true }), sec(4), sec(5, { locked: true })];
    expect(runs(s, true).map((r) => (r.locked ? r.items.map((x) => x.no) : r.s.no))).toEqual([1, [2, 3], 4, [5]]);
    expect(runs(s, false).map((r) => (r.locked ? r.items.map((x) => x.no) : r.s.no))).toEqual([1, 2, 3, 4, 5]);
  });
  it("cleanHtml drops scripts, handlers and javascript: links, keeps classes, tables and safe links (new tab for outside ones)", () => {
    const out = cleanHtml('<p class="kd-mut" onclick="x()">a<script>bad()</script></p><a href="javascript:alert(1)">j</a><a href="https://rbi.org.in">r</a><a href="/learn">l</a><table class="kd-t"><tr><td>1</td></tr></table><iframe src="https://x"></iframe>');
    expect(out).not.toMatch(/script|onclick|javascript|iframe/);
    expect(out).toContain('class="kd-mut"');
    expect(out).toMatch(/<a href="https:\/\/rbi\.org\.in" target="_blank" rel="noopener noreferrer">r<\/a>/);
    expect(out).toContain('<a href="/learn">l</a>');
    expect(out).toContain('<table class="kd-t">');
  });
  it("task #660 (35-ph1): cleanHtml puts a table that came without its scroll box into one (.kd-tw), and leaves a wrapped one alone", () => {
    const bare = cleanHtml('<h3>Largest programmes</h3><table class="kd-t kd-wide"><thead><tr><th>Programme</th><th>A</th><th>B</th><th>C</th><th>D</th><th>E</th><th>F</th><th>G</th></tr></thead><tbody><tr><td>x</td><td>1</td><td>2</td><td>3</td><td>4</td><td>5</td><td>6</td><td>7</td></tr></tbody></table>');
    expect(bare).toMatch(/^<h3>Largest programmes<\/h3><div class="kd-tw"><table class="kd-t kd-wide">/);
    const wrapped = cleanHtml('<div class="kd-tw"><table class="kd-t"><tbody><tr><td>1</td></tr></tbody></table></div>');
    expect(wrapped.match(/kd-tw/g)).toHaveLength(1);
    expect(cleanHtml("<table><tbody><tr><td>1</td></tr></tbody></table>")).toBe('<div class="kd-tw"><table class="kd-t"><tbody><tr><td>1</td></tr></tbody></table></div>');   // a bare table gets the doc table's class too
  });
  it("sortTable: numbers by value (₹, commas, minus signs), text A to Z, a second press reverses", () => {
    document.body.innerHTML = "<table><tbody><tr><td>B</td><td>₹1,200</td></tr><tr><td>A</td><td>−3</td></tr><tr><td>C</td><td>45.5</td></tr></tbody></table>";
    const t = document.querySelector("table")!;
    sortTable(t, 1, 1);
    expect([...t.tBodies[0].rows].map((r) => r.cells[0].textContent)).toEqual(["A", "C", "B"]);
    sortTable(t, 1, -1);
    expect([...t.tBodies[0].rows].map((r) => r.cells[0].textContent)).toEqual(["B", "C", "A"]);
    sortTable(t, 0, 1);
    expect([...t.tBodies[0].rows].map((r) => r.cells[0].textContent)).toEqual(["A", "B", "C"]);
  });
  it("peer filters (spec 7a): chips of one kind widen, kinds narrow, none on passes every row", () => {
    const head = ["Bank", "Profit ₹ cr", "Profit YoY %", "GNPA %"];
    const rows = [["HDFC Bank · New private", "16,000", "12", "1.3"], ["Karur Vysya · Old private", "500", "-4", "2.4"], ["IDBI Bank · Other", "-100", "5", "3.1"]];
    const g = PEER_FILTERS.banks;
    const keep = (on: string[]) => rows.filter((r) => passes(r, head, g, new Set(on))).map((r) => r[0].split(" ·")[0]);
    expect(keep([])).toEqual(["HDFC Bank", "Karur Vysya", "IDBI Bank"]);
    expect(keep(["Bank type:New private", "Bank type:Old private"])).toEqual(["HDFC Bank", "Karur Vysya"]);
    expect(keep(["Bank type:New private", "Bank type:Old private", "Profit:Grew"])).toEqual(["HDFC Bank"]);
    expect(keep(["Profit:Fell or loss"])).toEqual(["Karur Vysya", "IDBI Bank"]);
    expect(keep(["Bad loans:GNPA 2% or more"])).toEqual(["Karur Vysya", "IDBI Bank"]);
  });
});

const hub = (o: Partial<Hub> = {}): Hub => ({
  plan: "out", signed_in: false, ai_on: false, as_of: "2026-12-10", families: { industries: 290, economy: 35, indices: 7, tools: 45 }, published: { industries: 30, economy: 15 },
  for_you: { signed_in: false, docs: [], economy: [], followed: [] },
  changes: [1, 2, 3, 4, 5, 6].map((i) => ({ doc_id: i % 2 ? "A" + i : "B" + i, doc: "Doc " + i, to: "/learn/x" + i, family: (i % 2 ? "A" : "B") as "A" | "B", date: `2026-12-0${i}`, html: "Line " + i, importance: 1, new: false })),
  feed: [1, 2, 3, 4, 5, 6].map((i) => ({ doc_id: "A" + i, doc: "Doc " + i, to: "/learn/x" + i, family: "A" as const, date: `2026-12-0${i}`, html: "Line " + i, importance: 1, new: false })),
  calendar: { rows: [{ date: "2027-02-01", title: "Union Budget 2027-28", doc: "/learn/economy/union-budget" }], more: false, note: "Monthly release dates are added when the calendars are loaded." },
  tiles: null, tiles_lead: "",
  economy: [{ group: "Inflation", docs: [{ doc_id: "B05", name: "CPI inflation (retail)", to: "/learn/economy/cpi-inflation", freq: "Monthly", this_week: false, synonyms: [] },
    { doc_id: "B06", name: "WPI and producer prices", to: null, freq: "Monthly", this_week: false, synonyms: [] }] },
    { group: "RBI and rates", docs: [{ doc_id: "B03", name: "RBI monetary policy", to: "/learn/economy/rbi-monetary-policy", freq: "When news lands", this_week: true, synonyms: [] }] }],
  macros: [{ doc_id: "M1", name: "Financial Services", to: "/learn/sectors/financial-services", companies: 300, sectors: [{ doc_id: "S1", name: "Financial Services", to: null, industries: [
    { doc_id: "I1", name: "Banks", to: "/learn/sectors/financial-services/banks", companies: 40, state: { code: "fading", word: "Losing steam" }, subs: [{ doc_id: "U1", name: "Private Sector Bank", to: "/learn/sectors/financial-services/banks/private-sector-bank", companies: 20 }] },
    { doc_id: "I2", name: "Insurance", to: null, companies: 12, state: { code: "washout", word: "Below trend" }, subs: [] }] }] }],
  moving_now: { locked: true, opens_on: "Platinum", line: "Every industry grouped by its Sector Pulse state." },
  pulse_date: "2026-10-29", indices: [{ name: "Nifty 50", to: null }], tools: [{ name: "Stock screener", group: "", to: null }],
  also: [{ name: "Glossary", to: "/glossary" }], starters: ["What does CPI inflation measure?"], disclaimer: "Information only, not investment advice.",
  ...o,
});

describe("the hub (spec 7, 7a)", () => {
  it("What changed: the newest 4, Show all; a filter shows every match with n of N, and an empty state with Clear", () => {
    const { container } = wrap(<HubView h={hub()} />);
    const card = screen.getByRole("heading", { name: "What changed" }).parentElement!;
    expect(card.querySelectorAll(".lk-chg li")).toHaveLength(4);
    expect(within(card).getByText("4 of 6")).toBeTruthy();
    fireEvent.click(within(card).getByRole("button", { name: "Show all 6" }));
    expect(card.querySelectorAll(".lk-chg li")).toHaveLength(6);
    fireEvent.click(within(card).getByRole("button", { name: "Economy" }));
    expect(within(card).getByText("3 of 3")).toBeTruthy();
    expect(within(card).queryByRole("button", { name: "Your docs" })).toBeNull();   // signed out: no Your docs filter
    expect(container.querySelector("#today")).toBeTruthy();
  });
  it("the economy directory: filters with n of N; a doc not yet published is marked Being written, not linked", () => {
    wrap(<HubView h={hub()} />);
    const box = screen.getByText(/All 3 economy docs/).closest("details")!;
    expect(within(box).getByText("3 of 3")).toBeTruthy();
    expect(within(box).getByText("Being written")).toBeTruthy();
    expect(within(box).queryByRole("link", { name: "WPI and producer prices" })).toBeNull();
    fireEvent.click(within(box).getByRole("button", { name: "Out this week" }));
    expect(within(box).getByText("1 of 3")).toBeTruthy();
    fireEvent.click(within(box).getByRole("button", { name: "Daily" }));
    expect(within(box).getByText("0 of 3")).toBeTruthy();
    fireEvent.click(within(box).getByRole("button", { name: "Clear" }));
    expect(within(box).getByText("3 of 3")).toBeTruthy();
  });
  it("industries: the Pulse state is on every plan; the state filters and Moving now are Platinum only (locked, with See plans)", () => {
    const { container } = wrap(<HubView h={hub()} />);
    const ind = container.querySelector("#industries")!;
    expect(ind.querySelector(".lk-st-fading")).toBeTruthy();
    expect(ind.querySelector(".lk-chip.is-locked")!.textContent).toBe("Rising together");
    fireEvent.click(within(ind as HTMLElement).getByRole("button", { name: /Moving now/ }));
    expect(ind.textContent).toContain("Moving now opens on Platinum");
    fireEvent.click(within(ind as HTMLElement).getByRole("button", { name: "A to Z" }));
    fireEvent.change(within(ind as HTMLElement).getByPlaceholderText(/Type to filter/), { target: { value: "insur" } });
    expect(ind.textContent).toContain("1 of 2 industries");
    fireEvent.click(within(ind as HTMLElement).getAllByRole("button", { name: "Clear" })[0]);
    expect(ind.textContent).toContain("2 of 2 industries");
  });
  it("Platinum: the state chips filter, and Moving now groups the industries by state", () => {
    const h = hub({ plan: "plat", signed_in: true, moving_now: { locked: false, groups: [{ code: "fading", word: "Losing steam", industries: [{ doc_id: "I1", name: "Banks", to: "/learn/sectors/financial-services/banks", sector: "Financial Services" }] }] } });
    const { container } = wrap(<HubView h={h} />);
    const ind = container.querySelector("#industries")! as HTMLElement;
    fireEvent.click(within(ind).getByRole("button", { name: "Below trend" }));
    expect(ind.textContent).toContain("1 of 2 industries");
    fireEvent.click(within(ind).getByRole("button", { name: "Below trend" }));
    fireEvent.click(within(ind).getByRole("button", { name: "Moving now" }));
    expect(within(ind).getByRole("link", { name: "Banks" })).toBeTruthy();
  });
});

describe("entry points and menus (spec 8)", () => {
  it("E1: the line under the classification gives the state, the latest change and Open the 2-minute view", () => {
    const e = { doc: { doc_id: "U1", name: "Private Sector Bank", level: "sub", to: "/learn/sectors/financial-services/banks/private-sector-bank", exact: true }, line: "x", companies: 20,
      state: { code: "fading", word: "Losing steam" }, change: { date: "2026-12-08", text: "The Banks industry stayed Ahead and gaining." } };
    const { container } = wrap(<DocLine e={e} />);
    expect(container.textContent).toBe("Industry nowLosing steam8 Dec 2026: The Banks industry stayed Ahead and gaining.2-minute view ›");
    expect(container.querySelector("a")!.getAttribute("href")).toBe(e.doc.to);
  });
  it("E1, E2 and E6 are wired where the spec puts them; the routes exist", () => {
    const hero = readFileSync(join(SRC, "stock/Hero.tsx"), "utf8");
    expect(hero).toMatch(/<ClassPathDoc symbol=\{p\.symbol\}/);
    expect(hero).toMatch(/className="hc-doc" title="Open its Learn page"><b>\{tidyClass\(c\[l\] \?\? ""\)\}<\/b><\/Link>/);
    expect(readFileSync(join(SRC, "components/screener/ScreenerFrame.tsx"), "utf8")).toMatch(/<DocChip industry=\{r\.lv\?\.industry\} index=\{docIndex\} \/>/);
    // task #750: the new search panel asks the same endpoint (gspData.ts) and lists the docs as "Guides in Learn"
    expect(readFileSync(join(SRC, "components/search/gspData.ts"), "utf8")).toMatch(/\/api\/learn\/search\?q=/);
    expect(readFileSync(join(SRC, "components/search/SearchOverlay.tsx"), "utf8")).toMatch(/"Guides in Learn"/);
    const app = readFileSync(join(SRC, "App.tsx"), "utf8");
    for (const p of ['path="learn"', 'path="learn/sectors/*"', 'path="learn/economy/*"']) expect(app).toContain(p);
  });
  it("styles: tokens only (no raw colours, numeric radius or font sizes in the Learn files)", () => {
    for (const f of ["styles/learn640.css", "styles/learn640e.css"]) {
      const css = readFileSync(join(SRC, f), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
      expect(css, f).not.toMatch(/#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/);
      expect(css, f).not.toMatch(/border-radius:\s*(?!50%)\d/);   // 50% (a dot) is allowed
      expect(css, f).not.toMatch(/font-size:\s*\d/);
    }
  });
});


describe("page description from a lead (CodeQL, PR #1423)", () => {
  it("keeps only the text: tags, even broken or nested ones, never survive", () => {
    expect(plainText("Banks <b>lend</b> money.")).toBe("Banks lend money.");
    expect(plainText("a <scr<script>ipt>alert(1)</script> b")).not.toMatch(/<script/i);
    expect(plainText("<img src=x onerror=alert(1)>words")).toBe("words");
    expect(plainText(undefined)).toBeUndefined();
  });
});

describe("task #660 (35-d3, 35-ph3, 35-2)", () => {
  const many = (n: number): Hub => {
    const h = hub();
    h.macros[0].sectors[0].industries = Array.from({ length: n }, (_, i) => ({ doc_id: "I" + i, name: `Industry ${String(i).padStart(2, "0")}`, to: null, companies: 30, state: null, subs: [] })) as Hub["macros"][0]["sectors"][0]["industries"];
    return h;
  };
  it("35-d3: A to Z shows the first 12 and Show all (N); a filter shows every match", () => {
    const { container } = wrap(<HubView h={many(59)} />);
    const ind = container.querySelector("#industries")! as HTMLElement;
    fireEvent.click(within(ind).getByRole("button", { name: "A to Z" }));
    expect(AZ_FIRST).toBe(12);
    expect(ind.querySelectorAll(".kh-az > li")).toHaveLength(12);
    fireEvent.change(within(ind).getByPlaceholderText(/Type to filter/), { target: { value: "Industry 1" } });
    expect(ind.querySelectorAll(".kh-az > li")).toHaveLength(10);   // 10 to 19: every match, no cap
    fireEvent.change(within(ind).getByPlaceholderText(/Type to filter/), { target: { value: "" } });
    fireEvent.click(within(ind).getByRole("button", { name: "Show all (59)" }));
    expect(ind.querySelectorAll(".kh-az > li")).toHaveLength(59);
  });
  it("35-ph3: on a phone the hints are short and the filter chips are one sideways row", () => {
    const mm = window.matchMedia;
    window.matchMedia = ((q: string) => ({ matches: q.includes("max-width: 640px"), media: q, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}, onchange: null, dispatchEvent: () => false })) as unknown as typeof window.matchMedia;
    try {
      const { container } = wrap(<HubView h={hub()} />);
      expect(screen.getByPlaceholderText(PH_SEARCH_PHONE)).toBeTruthy();
      expect(screen.getByPlaceholderText(PH_FILTER_PHONE)).toBeTruthy();
      expect(container.querySelector(".kh-ifilt > .kh-ichips > .lk-chip")).toBeTruthy();
    } finally { window.matchMedia = mm; }
    const css = readFileSync(join(SRC, "styles/learn640.css"), "utf8");
    expect(css).toMatch(/\.kh-ifilt \.kh-ichips \{ display: flex; flex-wrap: nowrap; gap: 6px; width: 100%; overflow-x: auto;/);
    expect(css).toMatch(/\.kh-tchips \{ flex-wrap: nowrap; overflow-x: auto;/);
  });
  it("35-2: F&O module cards are not stretched to the tallest in their row", () => {
    expect(readFileSync(join(SRC, "styles/academy.css"), "utf8")).toMatch(/\.fa-mods \{ display: grid; grid-template-columns: repeat\(2, minmax\(0, 1fr\)\); gap: 16px; align-items: start; \}/);
  });
});
