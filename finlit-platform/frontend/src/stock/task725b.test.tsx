// @vitest-environment jsdom
// Task #725 part B (company report pack of 14 Dec 2026): each change of sections 11 to 17 and the site footer locked by a test.
// The change numbers are those of the pack's 01_changes.md.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import FIX from "../components/world/links647.fixture.json";
import { statsTable } from "../lib/worldStats";
import { evenWidths } from "../lib/evenWidths";
import { othersRange, peerTable } from "../lib/peerCompare";
import type { LinkStats, LinksView } from "../lib/worldLinks";
import type { Row } from "../lib/screener";

let links: unknown = null;
vi.mock("../lib/api", async (orig) => {
  const real = await orig<typeof import("../lib/api")>();
  return { ...real, apiGet: async (url: string) => {
    if (url === "/api/world/status") return { desk: true, adminOnly: true };
    if (url.startsWith("/api/world/links/")) return links;
    throw Object.assign(new Error("not stood in: " + url), { status: 503 });
  } };
});
import { GlobalLinksSlot } from "../components/world/GlobalLinksSlot";
import { NewsSection } from "./NewsSection";

afterEach(cleanup);
const src = (p: string) => readFileSync(resolve(__dirname, "..", p), "utf8");
const css = (p: string) => src(p).replace(/\/\*[\s\S]*?\*\//g, "");
const B = () => css("styles/task725b.css");

// the sentences as the server writes them (backend finlit/world/betas_api.py describe(), analogs_api.py analog_line())
const SECTOR_STATS: LinkStats = {
  caption: "Past co-movement, not a forecast. Computed by FinLit.",
  sector: { code: "oil", name: "Oil marketing", why: null, analogs: [
    { driver: "crude-oil", trigger: "brent_up", status: "ok", line: "In 8 episodes from 3 Jan 2025 to 2 Oct 2026 (their end dates) when Brent crude rose 5% or more within a week, Oil marketing's return over the 5 sessions after each episode, less the Nifty 500's, had a median of +0.87% (middle half -0.66% to +2.07%); it was above the Nifty 500's in 5 of 8." },
    { driver: "crude-oil", trigger: "brent_down", status: "n_small", line: "N too small: 7 episodes from 3 Jan 2025 to 2 Oct 2026 when Brent crude fell 5% or more within a week; at least 8 needed." },
  ], rows: [
    { driver: "crude-oil", factor: "brent", status: "ok", line: "Over 233 sessions from 2 Dec 2025 to 9 Dec 2026, Oil marketing moved on average -0.03% with each 1% move in Brent crude on the same sessions (standard error 0.04, t -0.8, R squared 0.00; the sign held in 3 of 5 blocks)." },
    { driver: "crude-oil", factor: "brent", status: "n_small", line: "N too small: 233 sessions from 2 Dec 2025 to 9 Dec 2026; at least 250 needed for the 250-session window." },
  ] },
  company: { why: null, events: [], rows: [
    { driver: "crude-oil", factor: "brent", status: "ok", line: "Over 233 sessions from 2 Dec 2025 to 9 Dec 2026, Reliance Industries Ltd moved on average 0.00% with each 1% move in Brent crude on the same sessions (standard error 0.03, t 0.1, R squared 0.00; the sign held in 2 of 5 blocks)." },
  ] },
} as unknown as LinkStats;

describe("36 · Global links statistics as one readable table (lib/worldStats.ts)", () => {
  const t = statsTable(SECTOR_STATS, "Reliance Industries Ltd")!;
  it("each check a row, the sector and the company side by side; each cell the figure in plain words with a label and the original sentence", () => {
    expect(t.cols).toEqual([{ name: "FinLit sector: Oil marketing", sector: true }, { name: "Reliance Industries Ltd", sector: false }]);
    expect(t.rows.map((r) => r.label)).toEqual(["Brent crude: each 1% daily move", "After Brent crude rose 5%+ in a week (next 5 sessions, against the Nifty 500)", "After Brent crude fell 5%+ in a week", "Brent crude: each 1% daily move (250-session window)"]);
    const beta = t.rows[0].cells;
    expect(beta[0]).toMatchObject({ big: "−0.03%", sub: "on the same day · sign held in 3 of 5 periods · 233 sessions", verdict: ["No clear link", "none"] });
    expect(beta[0]!.line).toContain("moved on average −0.03%");   // the true minus sign in the kept sentence
    expect(beta[1]).toMatchObject({ big: "0.00%", verdict: ["No clear link", "none"] });
    expect(t.rows[1].cells[0]).toMatchObject({ big: "+0.87% median", sub: "middle half −0.66% to +2.07% · 8 cases", verdict: ["Beat the index 5 of 8", "ok"] });
    expect(t.rows[1].cells[1]).toBeNull();   // not worked out for the company: the table prints "—" and says so
    expect(t.rows[2].cells[0]).toMatchObject({ big: "Not enough data", sub: "only 7 cases; 8 needed", small: true });
    expect(t.rows[3].cells[0]).toMatchObject({ big: "Not enough data", sub: "only 233 sessions; 250 needed", small: true });
    expect(t.other).toEqual([]);
  });
  it("a one-line summary says what the table adds up to; it describes and never advises", () => {
    expect(t.summary).toBe("Day to day, neither Oil marketing nor Reliance Industries Ltd moved in step with Brent crude over the window shown. After Brent crude rose 5%+ in a week, Oil marketing did better than the Nifty 500 in 5 of 8 cases (median +0.87% over the next sessions). 2 checks have too few cases to read yet.");
    expect([t.readable, t.tooFew]).toEqual([3, 2]);
    expect(t.summary).not.toMatch(/\b(buy|sell|hold|target|best|should)\b/i);
  });
  it("labels: a t of 2 or more with the sign held in most blocks is a clear link, a t of 2 alone some link; an episode lagging is said so", () => {
    const one = (line: string) => statsTable({ caption: "", sector: { code: "x", name: "X", why: null, rows: [{ driver: null, status: "ok", line }], analogs: [] } } as unknown as LinkStats, "Co")!.rows[0].cells[0]!;
    expect(one("Over 240 sessions from 1 Jan 2026 to 1 Dec 2026, X moved on average 0.41% with each 1% move in Brent crude on the same sessions (standard error 0.1, t 4.1, R squared 0.12; the sign held in 5 of 5 blocks).").verdict).toEqual(["Clear link", "ok"]);
    expect(one("Over 240 sessions from 1 Jan 2026 to 1 Dec 2026, X moved on average 0.41% with each 1% move in Brent crude on the same sessions (standard error 0.1, t 2.3, R squared 0.02; the sign held in 2 of 5 blocks).").verdict).toEqual(["Some link", "mid"]);
    expect(one("In 10 episodes from 1 Jan 2025 to 1 Dec 2026 (their end dates) when the rupee weakened 2% or more within a month, X's return over the 20 sessions after each episode, less the Nifty 500's, had a median of -1.20% (middle half -2.00% to 0.40%); it was above the Nifty 500's in 2 of 10.").verdict).toEqual(["Lagged the index 8 of 10", "neg"]);
    const two = statsTable({ caption: "", sector: { code: "x", name: "X", why: null, analogs: [], rows: [
      { driver: null, factor: "brent", status: "ok", line: "Over 240 sessions from 1 Jan 2026 to 1 Dec 2026, X moved on average 0.01% with each 1% move in Brent crude on the same sessions (standard error 0.1, t 0.1, R squared 0.00; the sign held in 3 of 5 blocks)." },
      { driver: null, factor: "shortfall", status: "ok", line: "Over 243 sessions from 2 Dec 2025 to 9 Dec 2026, X moved on average -0.04% with each 1-point change in the shortfall on the same sessions (standard error 0.05, t -0.7, R squared 0.00; the sign held in 2 of 5 blocks)." }] } } as unknown as LinkStats, "Co")!;
    expect(two.rows.map((r) => r.label)).toEqual(["Brent crude: each 1% daily move", "The shortfall: each 1-point daily change"]);
    expect(two.summary).toBe("Day to day, X did not move in step with Brent crude or the shortfall over the window shown.");
    // a sentence the table cannot read stays as written, under it
    expect(statsTable({ caption: "", sector: { code: "x", name: "X", why: null, rows: [{ driver: null, status: "ok", line: "Something new from the server." }], analogs: [] } } as unknown as LinkStats, "Co")).toBeNull();
  });
});

// a company view with more stories than the first five, all of one kind, and the statistics above
const story = (i: number) => ({ id: 100 + i, title: `Story number ${i}`, outlet: "Example Times", outlets: i + 1, lastSeen: "2026-12-13T10:00:00+00:00", lastSeenText: `${i} h ago`, href: `/world/story/${100 + i}`, how: "direct",
  links: [{ driver: null, kind: "direct", kindLabel: "Names the company", line: "The story's reports name Asian Paints." }] });
const VIEW = { ...(FIX.admin as unknown as LinksView), stories: Array.from({ length: 9 }, (_, i) => story(i + 1)), moreStories: 0, stats: SECTOR_STATS } as unknown as LinksView;
const showLinks = async () => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter><GlobalLinksSlot kind="stock" id="ASIANPAINT" /></MemoryRouter></QueryClientProvider>);
  await screen.findByText("Stories in the last 7 days");
  return document.querySelector("section.card.wgl") as HTMLElement;
};

describe("Global links on the company report (changes 33, 35, 37, 56, 58)", () => {
  beforeEach(() => { links = VIEW; });
  it("37 · the larger title with the two small labels, the AI button on the right; 33 · How links are found is a grey dot by the title", async () => {
    const el = await showLinks();
    expect(el.classList.contains("fx-gtop")).toBe(true);
    const h = el.querySelector(".wgl-title")!;
    expect(h.querySelector(".dn-dot")!.getAttribute("aria-label")).toBe("How links are found");
    expect(el.querySelector("details.wgl-method")).toBeNull();
    fireEvent.click(h.querySelector(".dn-dot")!);
    expect(document.querySelector(".dn-pop")!.textContent).toContain((FIX.admin as unknown as LinksView).method[0]);
    const c = B();
    expect(c).toMatch(/section\.card\.wgl\.fx-gtop \.wgl-title \{ font-size: var\(--fs-24\);/);
    expect(c).toMatch(/section\.card\.wgl\.fx-gtop \.wak-open \{ margin-left: auto; font-size: var\(--fs-13\); padding: 7px 14px; min-height: 0; border-radius: var\(--ui-r-pill\);/);
    expect(c).toContain('.wak-open::before { content: "✦";');
    expect(c).toMatch(/section\.card\.wgl \.wgl-disc \{ max-width: none; \}/);   // the closing note on one line
  });
  it("56 · the intro is one short line, the full text behind the grey dot at its end; the sector path stays below", async () => {
    const el = await showLinks();
    const line = el.querySelector("p.wgl-line")!;
    expect(line.firstChild!.textContent).toBe("World drivers that reach Asian Paints, and the last 7 days of linked stories.");
    fireEvent.click(line.querySelector(".dn-dot")!);
    expect(document.querySelector(".dn-pop")!.textContent).toContain((FIX.admin as unknown as LinksView).line);
    expect(line.nextElementSibling!.className).toBe("wgl-place");
  });
  it("37 · four tiles say how many stories, drivers, disclosed figures and readable statistics there are; tapping one opens that tab (33)", async () => {
    const el = await showLinks();
    const tiles = [...el.querySelectorAll(".fx-gsum .fx-gt")].map((t) => t.textContent);
    expect(tiles[0]).toBe("9stories in the last 7 days");
    expect(tiles[2]).toBe("1disclosed figure");
    expect(tiles[3]).toBe("3readable statistics, 2 with too few cases");
    const tabs = within(el.querySelector(".fx-gtabs") as HTMLElement).getAllByRole("tab");
    expect(tabs.map((t) => t.textContent)).toEqual(["Stories", "Drivers", "Disclosed exposure", "Statistics"]);
    expect(tabs[0].getAttribute("aria-selected")).toBe("true");
    fireEvent.click(el.querySelectorAll(".fx-gsum .fx-gt")[3]);
    expect(tabs[3].getAttribute("aria-selected")).toBe("true");
    const panel = document.getElementById(tabs[3].getAttribute("aria-controls")!)!;
    expect(panel.hidden).toBe(false);
    expect(panel.querySelector(".fx-st-sum")!.textContent).toContain("Day to day, neither Oil marketing nor Asian Paints moved in step with Brent crude");
    expect([...panel.querySelectorAll(".fx-st-hd [role=columnheader]")].map((x) => x.textContent)).toEqual(["Check", "FinLit sector: Oil marketing", "Asian Paints"]);
    expect(panel.querySelector(".fx-v.fx-v-ok")!.textContent).toBe("Beat the index 5 of 8");
    expect(panel.textContent).toContain("Not worked out for this");
    expect(panel.querySelectorAll(".fx-sc-i button").length).toBeGreaterThan(0);   // the i with the full sentence
  });
  it("35, 58 · stories: one calm line each (headline, outlets chip, time); the shared label once by the heading; the first 5, then Show more", async () => {
    const el = await showLinks();
    const list = el.querySelector("ul.wgl-stories.fx-st2")!;
    expect(list.classList.contains("fx-st-same")).toBe(true);
    expect(el.querySelector(".fx-st-all")!.textContent).toBe("All name the company");
    expect(list.querySelectorAll(".wgl-how")).toHaveLength(0);
    expect(list.querySelectorAll("li.wgl-story")).toHaveLength(5);
    const first = list.querySelector("li.wgl-story")!;
    expect([...first.querySelector(".wgl-story-h")!.children].map((x) => x.className)).toEqual(["wgl-story-t", "fx-so", "fx-stm"]);
    expect(first.querySelector(".fx-so")!.textContent).toBe("2 outlets");
    expect(first.querySelector(".wgl-via")).toBeNull();   // "The story's reports name …" adds nothing here: kept as the row's title only
    expect(first.querySelector(".wgl-story-h")!.getAttribute("title")).toBe("The story's reports name Asian Paints.");
    fireEvent.click(screen.getByRole("button", { name: "Show 4 more stories" }));
    expect(list.querySelectorAll("li.wgl-story")).toHaveLength(9);
    expect(screen.getByRole("button", { name: "Show fewer stories" })).toBeTruthy();
    const c = B();
    expect(c).toContain("ul.wgl-stories.fx-st2 a.wgl-story-t { text-decoration: none;");
    expect(c).toContain("ul.wgl-stories.fx-st2 a.wgl-story-t:hover { text-decoration: underline;");
  });
  it("a story linked another way keeps its label and its line; sector, fund and ETF pages keep their own layout", async () => {
    links = { ...VIEW, stories: [...VIEW.stories.slice(0, 2), (FIX.admin as unknown as LinksView).stories[1]] };
    const el = await showLinks();
    expect(el.querySelector(".fx-st-all")).toBeNull();
    expect(el.querySelectorAll("ul.fx-st2 .wgl-how")).toHaveLength(3);
    expect(el.textContent).toContain("Crude oil reaches Paints (basic industry) through the input cost channel (direct link)");
    const gl = src("components/world/GlobalLinks.tsx");
    expect(gl).toContain(': report ? <ReportBody v={v} /> : <Body v={v} />}');
    expect(gl).toContain('const report = kind === "stock";');
  });
  it("the admin check stays: the block shows Administrators only while the desk is closed to members", async () => {
    const el = await showLinks();
    expect(el.querySelector(".wgl-admin")!.textContent).toBe("Administrators only");
    expect(el.querySelector(".wgl-disc")!.textContent).toContain("not investment advice");
  });
});

describe("16 News & filings (changes 38, 57)", () => {
  const e = { announcements: Array.from({ length: 5 }, (_, i) => ({ date: `2026-11-1${i}`, time: "10:00", category: i ? "Board Meeting" : "Copy of Newspaper Publication", description: `Filing ${i}`, title: `Filing title ${i}`, link: `https://nsearchives.nseindia.com/f${i}.pdf` })) } as never;
  it("57 · the count line is a grey dot at the end of the section description, no longer a note above the list", () => {
    render(<MemoryRouter><NewsSection e={e} name="TD Power Systems Ltd" symbol="TDPOWERSYS" /></MemoryRouter>);
    expect(document.querySelector(".nf-go-t p")).toBeNull();
    const dot = document.querySelector("#news ~ * .dn-dot, .sh-desc .dn-dot") as HTMLElement;
    fireEvent.click(dot);
    expect(document.querySelector(".dn-pop")!.textContent).toMatch(/5 filings with NSE in the feed( \(\d routine\))?, the newest on 14 Nov 2026\./);
  });
  it("38 · date, category and filing in fixed columns under a header row; the category a small label; titles underlined on hover only", () => {
    render(<MemoryRouter><NewsSection e={e} name="TD Power Systems Ltd" symbol="TDPOWERSYS" /></MemoryRouter>);
    expect([...document.querySelectorAll(".fx-fil-h span")].map((s) => s.textContent)).toEqual(["Date", "Category", "Filing (opens the document on NSE)"]);
    expect(document.querySelector("ol.nf-latest3.fx-fil")).toBeTruthy();
    const c = B();
    expect(c).toContain("ol.nf-latest3.fx-fil > li { grid-template-columns: 104px 170px minmax(0, 1fr);");
    expect(c).toMatch(/\.fx-fil-h \{ flex: 1 1 100%; display: grid; grid-template-columns: 104px 170px minmax\(0, 1fr\);/);
    expect(c).toContain("ol.nf-latest3.fx-fil .nf-l3-t a { text-decoration: none;");
    expect(c).toMatch(/@media \(max-width: 700px\) \{\s*\.co-report \.nf-go-card \.fx-fil-h \{ display: none; \}/);
  });
});

describe("12, 13, 14, 15: sections' own fixes", () => {
  it("13 · dividends: the ₹ labels get a background above the average line, AVERAGE at its left end", () => {
    const c = B();
    expect(c).toContain(".co-report .dbars .dcol span { background: var(--s1); padding: 0 4px; border-radius: var(--ui-r-mark); position: relative; z-index: 2; }");
    expect(c).toContain(".co-report .dbars .avgline { z-index: 1; }");
    expect(c).toContain(".co-report .dbars .avgline b { right: auto; left: 0; top: -22px; }");
  });
  it("14 · shareholding: Raised / Cut words (not Up / Down) when no shares were issued, a heading that says so, and labels of one width (34)", () => {
    expect(src("lib/ownView.ts")).toContain('mode === "trade" ? (up ? "Raised" : "Cut") : up ? "Up" : "Down"');   // the badges: lib/ownView.test.ts
    expect(src("stock/own/OwnMoves.tsx")).toContain("Who raised and who cut their stake");
    const a = document.createElement("div"), b = document.createElement("div");
    a.getBoundingClientRect = () => ({ width: 70 } as DOMRect); b.getBoundingClientRect = () => ({ width: 94.2 } as DOMRect);
    expect(evenWidths([a, b])).toBe(95);
    expect([a.style.minWidth, b.style.minWidth]).toEqual(["95px", "95px"]);
    expect(B()).toContain(".co-report .ow-move .ow-badge { display: inline-flex; justify-content: center; box-sizing: border-box; }");
  });
  it("15 · peers: the others' market value range says L Cr on both ends", () => {
    const row = (symbol: string, market_cap: number): Row => ({ symbol, name: symbol, pe: null, roe: null, sales_cagr: null, debt_to_equity: null, return_1y: null, market_cap } as Row);
    const cos = peerTable([row("A", 1889413), row("B", 204000), row("C", 82102)], [{ symbol: "A" }, { symbol: "B" }, { symbol: "C" }]);
    expect(othersRange(cos, "market_cap", "A")).toMatch(/^others ₹0\.82 L Cr to ₹2\.04 L Cr$/);
  });
  it("19 · phone: Most rising / Most falling sit inside their bands, one line each", () => {
    const s = src("stock/pack/IndustryNow.tsx");
    expect(s).toContain('className="ws54-tk ws54-tup ws54-bl-in">Most rising</text>');
    expect(s).toContain('className="ws54-tk ws54-tdn ws54-bl-in">Most falling</text>');
    expect(B()).toMatch(/@media \(max-width: 700px\) \{\s*\.co-report \.ws54-bl-out \{ display: none; \}\s*\.co-report \.ws54-bl-in \{ display: inline;/);
  });
  it("21 · phone: a long industry label wraps inside its tile", () => {
    expect(B()).toContain("@media (max-width: 700px) { .co-report a.ws-cell .sp-chip { white-space: normal; max-width: 100%; height: auto; line-height: 1.3; } }");
  });
  it("41 · the industry cycle's repeated line is gone; the loop line stays", () => {
    const p = css("styles/finlit-premium.css");
    expect(p).not.toMatch(/ol\.ws54-cycle::after \{[^}]*content: "\\21BB/);
  });
  it("29 · the colour key in 05 is a grey dot next to the card's heading", () => {
    const m = src("stock/MoreCharts.tsx");
    expect(m).toContain('icon="growth" full noteDot="The colours" note="Green is growth, red is decline.');
    expect(m).toContain("{note && noteDot ? <NoteDot title={noteDot}>{note}</NoteDot> : null}</h3>");
    expect(m).toContain('{note && !noteDot && <p className="cl-note">{note}</p>}');
  });
  it("52 · macro: Supporting, Weighing and Monitor are boxes with a coloured top line; name, value and effect line up", () => {
    const c = B();
    expect(c).toContain(".co-report .mo-panel .mo-col { min-width: 0; border: 1px solid var(--border); border-radius: var(--r-ctl); padding: 10px 12px; background: var(--s1); border-top: 3px solid var(--mc, var(--border)); }");
    expect(c).toContain("grid-template-columns: minmax(0, 1fr) auto 56px;");
    expect(c).toMatch(/:root:root\[data-theme="dark"\] \.co-report \.mo-panel \.mo-col\.pos \{ --mc: var\(--gain\); \}/);
  });
  it("55 · macro: the score history chart grows into its card's free room", () => {
    const m = src("stock/MacroOutlook.tsx");
    expect(m).toContain("export function useFillRoom(");
    expect(m).toContain("<Chart points={win} extra={extra.px} />");
    expect(B()).toContain(".co-report .mo-hist > .cz, .co-report .mo-hist > .cz > .cz-slot, .co-report .mo-hist > .cz > .cz-slot > .cz-host { flex: 1 1 auto; display: flex; flex-direction: column;");
  });
  it("53 · discussions: chips on one line, the name box and the button on one row, tighter cards", () => {
    const c = B();
    expect(c).toContain(".co-report .fo-rep .fo-counts.fo-tiles { display: flex; flex-wrap: wrap; gap: 8px; width: auto; }");
    expect(c).toMatch(/@media \(min-width: 900px\) \{\s*\.co-report \.fo-rep form\.fo-form \{ grid-template-columns: minmax\(0, 1fr\) auto;/);
    expect(c).toContain(".co-report .fo-rep .fo-card { padding: 10px 14px 10px 8px; row-gap: 4px; }");
  });
});

describe("13 peers table (changes 16, 31, 46, 50)", () => {
  it("one box: the sort control and the dot in the top row, the group labels beside them, sortable one-line headings, the company row with a gold edge", () => {
    const s = src("stock/pack/PeerBoxes.tsx"), c = B();
    expect(s).toContain('<div className="pc54-tbl" ref={tbl}>');
    expect(s).toMatch(/<div className=\{"pc54-grp pc54-top"[\s\S]*?<label className="pc54-sort">Sort by <select aria-label="Sort the peers by"/);
    expect(s).toContain('<option value="name">Company name</option>');
    expect(s).not.toContain('className="pc54-bar"');
    expect(c).toContain("grid-template-columns: 32px minmax(180px, 1fr) 108px 72px 72px 1px 104px 60px 62px 84px 82px 66px 32px;");
    expect(c).toContain(".co-report .pc54 .pc54-pz > li.pc54-li.me { background: linear-gradient(90deg, var(--gold-soft), transparent 70%); box-shadow: inset 4px 0 0 var(--gold); }");
    expect(c).toContain(".co-report .pc54 .pc54-head.pc54-h2 > span { text-wrap: nowrap; white-space: nowrap; }");
    expect(c).toMatch(/\.pc54-head\.pc54-h2 > span:nth-child\(3\) \{ align-self: stretch; margin: -6px 0; padding: 6px 0 6px 8px; border-left: 1px solid var\(--border-strong\);/);
    // 16: the Prism chip grows to fit its word, and every chip in the column takes the widest one's width
    expect(c).toContain(".co-report .pc54 .pc54-row .sbx.sbx-sm { width: auto; min-width: max-content; max-width: none; overflow: visible;");
    expect(s).toContain('evenWidths(el.querySelectorAll<HTMLElement>(".pc54-row .pc54-tc .sbx"))');
  });
});

describe("Site footer (changes 40, 54): every page's full footer", () => {
  it("six link groups in one row: Research split into Research and Tools and calculators, Company into Company and Help and legal", () => {
    const l = src("components/Layout.tsx");
    expect(l).toContain('{ title: "Tools and calculators", items: once(pick("research")).filter((it) => TOOL.test(it.label)) },');
    expect(l).toContain("<div><b>Help and legal</b><Link to=\"/calculators\">Calculators</Link><Link to=\"/glossary\">Glossary</Link>");
    expect(l).toContain('<footer className="band fx-foot fx-foot2">');
    expect(l).toContain('<div className="fcols fx-fcols fx-f6">');
    expect(l).not.toContain('className="fbrand"');
    // the brand line, e-mail and social buttons in the top card next to "Talk to the team"
    expect(l).toMatch(/<p className="fx-ftag">Research and tools for Indian stocks and funds\.<\/p>/);
    expect(l).toMatch(/<div className="fx-fcontact"><a href=\{`mailto:\$\{COMPANY\.email\}`\}>\{COMPANY\.email\}<\/a><SocialFollow \/><\/div>/);
    // the slim footer of the home page is unchanged
    expect(l).toContain('<footer className="band foot-slim">');
  });
  it("gold glow, gold headings with a fine line, gold hover, a boxed legal note; 6, then 3, then 2 columns; no text under 11 px", () => {
    const f = css("styles/footer725.css");
    expect(f).toContain("footer.band.fx-foot.fx-foot2 .fx-fcols.fx-f6{display:grid;grid-template-columns:repeat(6,minmax(0,1fr))!important;");
    expect(f).toMatch(/@media \(max-width:1100px\)\{footer\.band\.fx-foot\.fx-foot2 \.fx-fcols\.fx-f6\{grid-template-columns:repeat\(3,minmax\(0,1fr\)\)!important/);
    expect(f).toMatch(/@media \(max-width:700px\)\{[^\n]*\.fx-fcols\.fx-f6\{grid-template-columns:repeat\(2,minmax\(0,1fr\)\)!important\}/);
    expect(f).toContain("radial-gradient(900px 380px at 8% 0%, var(--ui-t725-ft-glow), transparent 62%)");
    expect(src("styles/ui-tokens.css")).toContain("--ui-t725-ft-glow: rgba(201, 162, 78, .16);");
    expect(f).toContain("color:var(--ui-t725-ft-gold)!important");
    expect(f).toContain("color:var(--ui-t725-ft-hover)!important;transform:translateX(3px)");
    expect(f).toContain("footer.band.fx-foot .ffine>span:first-child{background:var(--ui-t725-ft-box);border:1px solid var(--ui-t725-ft-box-line);border-radius:var(--r-ctl);padding:12px 14px}");
    expect(f).not.toMatch(/font(?:-size)?:[^;]*\d+(?:\.\d+)?px/);   // every size a type-scale token (12 px and up)
    // the phone keeps its own footer links: the app layout still hides the card and the columns there
    expect(src("styles/mobile-app.css")).toMatch(/:root:root footer\.band :is\(\.fcta, \.fcols, \.fslim, \.fslim-nav\) \{ display: none; \}/);
  });
});

describe("Part B page-wide checks", () => {
  it("no text under 11 px in the part's styles; every new colour has a dark value", () => {
    const c = B();
    expect(c).not.toMatch(/font(?:-size)?:[^;]*\d+(?:\.\d+)?px/);   // every size a type-scale token (12 px and up)
    for (const k of ["fx-v-mid", "fx-v-ok", "fx-v-neg"]) expect(c).toMatch(new RegExp(`:root:root\\[data-theme="dark"\\] \\.co-report \\.${k} \\{`));
  });
  it("the part's words describe and never advise", async () => {
    links = VIEW;
    const el = await showLinks();
    await waitFor(() => expect(el.querySelector(".fx-gsum")).toBeTruthy());
    const text = (el.textContent || "").replace(el.querySelector(".wgl-disc")!.textContent || "", "");
    expect(text).not.toMatch(/\b(buy|sell|hold|target|best|accumulate|reduce|avoid)\b/i);
  });
});
