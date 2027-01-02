// @vitest-environment jsdom
// Task #502 (dev pack 44, 2 Dec 2026), "Its closest peers": C4 (FinLit's three scores as chips, a line, the six figures; "Against Reliance" behind ⌄),
// C5 (Prism to one decimal, coloured by its word) and Part C D1 (the figures and scores come with the peers, never from the 900 KB screener list) and D2
// (a Prism score is coloured by its word everywhere it shows with its word).
import { readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PeerFigures, PeerPrism, Peers } from "../lib/api";
import { badgeView, goldDots, prismWordBand, PRISM_LEGEND } from "../lib/scoreBands";
import { rowView, scoreView } from "../lib/planScore";

const asked = vi.hoisted(() => [] as string[]);
vi.mock("../lib/api", async (orig) => ({ ...(await orig<typeof import("../lib/api")>()),
  apiGet: vi.fn(async (p: string) => { asked.push(p); throw Object.assign(new Error("not stood in: " + p), { status: 503 }); }) }));
import { PeerBoxes, istStamp, signed, trendOf } from "./pack/PeerBoxes";

afterEach(() => { cleanup(); asked.length = 0; });
const read = (p: string) => readFileSync(join(resolve(__dirname, ".."), p), "utf8");

// the six companies' figures and scores as read on 2 Dec 2026 (data/peers-scores-02dec.json of the pack)
const CO: [string, string, number, number, number, number, number, number, number, string, number, number][] = [
  ["RELIANCE", "Reliance Industries Ltd", 1852740, 22.8, 8.7, 17.2, 0.41, -12.0, 57.3, "AVERAGE", 63.0, -20.7],
  ["IOC", "Indian Oil Corporation Ltd", 203000, 4.3, 20.3, 11.6, 0.6, -11.9, 86.41, "STRONG", 1.0, -40.2],
  ["BPCL", "Bharat Petroleum Corporation Ltd", 131000, 8.5, 15.6, 11.4, 0.5, -14.8, 66.72, "HEALTHY", 22.9, -51.1],
  ["HINDPETRO", "Hindustan Petroleum Corporation Ltd", 82134, 57.2, 2.7, 12.1, 1.31, -15.1, 37.46, "WEAK", 33.9, -16.3],
  ["MRPL", "Mangalore Refinery & Petrochemicals Ltd", 28776, 6.6, 25.9, 15.6, 0.54, 4.4, 71.59, "HEALTHY", -15.6, -8.7],
  ["CHENNPETRO", "Chennai Petroleum Corporation Ltd", 19186, 3.4, 42.0, 13.4, 0.16, 43.6, 84.37, "STRONG", -24.0, 22.8],
];
const FIGS: Record<string, PeerFigures> = Object.fromEntries(CO.map(([s, , mc, pe, roe, sg, de, r1]) => [s, { market_cap: mc, pe, roe, sales_cagr: sg, debt_to_equity: de, return_1y: r1, as_of: "2026-12-01" }]));
const PRISM: Record<string, PeerPrism> = Object.fromEntries(CO.map(([s, , , , , , , , f, l, st, lt]) => [s, { prism_final: Math.round(f * 10) / 10, prism_label: l, prism_status: "RATED", prism_st_score: st, prism_lt_score: lt, prism_tech_at: "2026-11-30", scored_at: "2026-12-01T19:09:34+00:00" }]));
const DATA: Pick<Peers, "figures" | "prism" | "prismAsOf" | "techAsOf" | "scoresError"> = { figures: FIGS, prism: PRISM, prismAsOf: "2026-12-01T19:09:34+00:00", techAsOf: "2026-11-30", scoresError: null };
const peers = CO.slice(1).map(([symbol, name]) => ({ symbol, name }));

const ui = (data: typeof DATA | undefined, showScores = true) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}><MemoryRouter>
  <PeerBoxes self="RELIANCE" selfName="Reliance Industries Ltd" short="Reliance" me={{ market_cap: 1852740, pe: 22.8, roe: 8.7 }} peers={peers} data={data} showScores={showScores} />
</MemoryRouter></QueryClientProvider>);
const row = (sym: string) => (sym === "RELIANCE" ? document.querySelector(".pc54-row.me") : document.querySelector(`a.pc54-go[href="/stocks/${sym}"]`)!.closest(".pc54-row")) as HTMLElement;
const chips = (sym: string) => [...row(sym).querySelectorAll("b.tc")].map((b) => [b.textContent!.replace(/,.*$/, ""), b.className.replace("tc tc-", "")]);

describe("C4 · Columns, group labels, one grid, the line between the groups", () => {
  it("logo · Company · Prism · Short term · Long term │ Market value · P/E · ROE · Sales growth · Debt/equity · 1 year · ⌄, under Prism Fundamental scores and Screener figures", () => {
    ui(DATA);
    const head = [...document.querySelectorAll(".pc54-head.pc54-h2 > span")].map((s) => s.textContent);
    expect(head).toEqual(["", "Company", "Fundamental", "Short term", "Long term", "", "Market value", "P/E", "ROE", "Sales growth", "Debt/equity", "1 year", ""]);   // task #725 (change 31): one-line headings
    expect(document.querySelector(".pc54-head .pc54-sep")).toBeTruthy();
    // task #725 (changes 46, 50): the group labels are the box's top row, beside the sort control and the dot that explains the table
    expect([...document.querySelectorAll(".pc54-grp.pc54-top > :is(.g-sc, .g-fig)")].map((s) => [s.className, s.textContent])).toEqual([["g-sc", "Prism Fundamental scores"], ["g-fig", "Screener figures"]]);
    expect(document.querySelector(".pc54-grp.pc54-top > .pc54-about select")).toBeTruthy();
    for (const r of document.querySelectorAll(".pc54-row")) expect(r.children).toHaveLength(13);       // every row fills the same 13 columns as the header
    for (const r of document.querySelectorAll(".pc54-row")) expect(r.querySelector(".pc54-sep")).toBeTruthy();
    expect(row("IOC").textContent).toContain("₹2.03 L Cr");
  });
  it("the grid: 13 columns with a 1 px line, number columns right-aligned; below 1040 px narrow, below 860 px stacked 5 a line, below 520 px 3", () => {
    const css = read("stock/pack/peers502.css");
    expect(css).toContain("grid-template-columns: 32px minmax(140px, 1fr) minmax(48px, 54px) minmax(52px, 62px) minmax(52px, 62px) 1px");
    expect(css).toContain(".pc54 .pc54-head.pc54-h2 span:nth-child(n + 3) { text-align: right; }");
    expect(css).toMatch(/@container pc54 \(max-width: 1040px\)/); expect(css).toMatch(/@container pc54 \(max-width: 860px\)[\s\S]*repeat\(5, minmax\(0, 1fr\)\)/);
    expect(css).toMatch(/@container pc54 \(max-width: 520px\)[\s\S]*repeat\(3, minmax\(0, 1fr\)\)/);
    expect(read("stock/pack/peers54.css")).not.toMatch(/\.pc54-head, \.pc54-row \{ display: grid/);     // the old grid rules are gone (shipped with the new markup)
  });
  it("the no-score grid is a plain selector list, so the stacked phone rows outweigh it (an :is() with the 4-class header branch kept 9 columns on a phone)", () => {
    const css = read("stock/pack/peers502.css");
    expect(css).not.toMatch(/:is\([^)]*pc54-noz/);
    expect(css).toContain(".pc54 .pc54-head.pc54-h2.pc54-noz, .pc54 .pc54-noz .pc54-row {");
    const stacked = css.slice(css.indexOf("@container pc54 (max-width: 860px)"));
    expect(stacked).toContain(".pc54 .pc54-pz .pc54-row, .pc54 .pc54-noz .pc54-row { grid-template-columns: repeat(5, minmax(0, 1fr));");
  });
  it("a plan without FinLit Prism: no score columns and no group labels, the six figures as before", () => {
    ui(DATA, false);
    expect(document.querySelector(".pc54-grp :is(.g-sc, .g-fig)")).toBeNull();   // task #725 (change 50): the top row keeps only the sort control and the dot
    expect(document.querySelector(".pc54-head")!.textContent).not.toMatch(/Prism|Short term/);
    expect(document.querySelectorAll("b.tc")).toHaveLength(0);
    expect(screen.getByRole("combobox", { name: /Sort the peers by/ }).textContent).not.toContain("Short term");
  });
});

describe("C4 / C5 · Score chips", () => {
  it("Prism: the one score badge (task #542 item 54), a whole number as on each company's own page; its colour follows its word", () => {
    ui(DATA);
    const badge = (sym: string) => { const b = row(sym).querySelector(".sbx") as HTMLElement; return [b.querySelector(".sbx-n")!.textContent, b.querySelector(".sbx-w")!.textContent, b.dataset.band]; };
    expect(badge("RELIANCE")).toEqual(["57", "Average", "mid"]);     // Average: amber
    expect(badge("IOC")).toEqual(["86", "Strong", "hi"]);            // Strong: green
    expect(badge("BPCL")).toEqual(["67", "Healthy", "hi"]);          // Healthy 66.7: green, like Healthy 71.6 (D2: one word, one colour)
    expect(badge("MRPL")).toEqual(["72", "Healthy", "hi"]);
    expect(badge("HINDPETRO")).toEqual(["38", "Weak", "lo"]);        // Weak: red
    expect(badge("CHENNPETRO")).toEqual(["84", "Strong", "hi"]);
    expect(row("IOC").querySelector(".sbx")!.getAttribute("aria-label")).toBe("Prism Fundamental 86 out of 100: Strong");
  });
  it("every chip class is namespaced (tc-…): a bare word such as `side` took the sidebar's rule (sticky, 92 px wide) and overlapped the next chip", () => {
    ui(DATA);
    const words = new Set([...document.querySelectorAll(".pc54 b.tc")].flatMap((b) => [...b.classList]));
    expect([...words].every((c) => c === "tc" || c.startsWith("tc-"))).toBe(true);
    expect(words.has("tc-side") && words.has("tc-up") && words.has("tc-down")).toBe(true);
    expect(document.querySelector(".pc54 .side, .pc54 .up, .pc54 .down, .pc54 .none, .pc54 .sk")).toBeNull();
  });
  it("Short and Long term: whole numbers with their sign, in the technical bands, each with its word", () => {
    ui(DATA);
    expect(chips("IOC")).toEqual([["+1", "side"], ["−40", "down"]]);
    expect(chips("RELIANCE")).toEqual([["+63", "up"], ["−21", "down"]]);
    expect(chips("BPCL")).toEqual([["+23", "up"], ["−51", "down"]]);
    expect(chips("CHENNPETRO")).toEqual([["−24", "down"], ["+23", "up"]]);
    expect((row("BPCL").querySelectorAll("b.tc")[0] as HTMLElement).title).toBe("Short term +23: uptrend");
    expect([50, 20, 19, -19, -20, -49, -50].map((v) => trendOf(v).word)).toEqual(["strong uptrend", "uptrend", "sideways", "sideways", "downtrend", "downtrend", "strong downtrend"]);
    expect([0.4, -0.4, 22.9].map(signed)).toEqual(["0", "0", "+23"]);
  });
  it("while the scores are on their way a grey bar waits (never a dash); a dash only for a company with no rating, with its reason", () => {
    ui({ ...DATA, prism: undefined });
    expect(document.querySelectorAll("b.tc.tc-sk").length).toBe(18);
    expect(document.body.textContent).not.toContain("–");
    cleanup();
    ui({ ...DATA, prism: { ...PRISM, HINDPETRO: null, MRPL: { ...PRISM.MRPL, prism_final: null, prism_status: "NOT RATED", prism_st_score: null, prism_lt_score: null } } });
    const h = row("HINDPETRO").querySelector("b.tc") as HTMLElement;
    expect(h.textContent).toBe("–, FinLit Prism has not rated this company yet."); expect(h.title).toBe("FinLit Prism has not rated this company yet.");
    expect((row("MRPL").querySelector("b.tc") as HTMLElement).title).toBe("FinLit Prism could not rate this company: the evidence is too thin.");
    cleanup();
    ui({ ...DATA, figures: null, prism: null, scoresError: "The peers' figures and Prism Fundamental scores could not be read just now. Try again in a moment." });
    expect(screen.getByRole("status").textContent).toContain("could not be read just now");
    expect(document.querySelectorAll("b.tc.tc-sk")).toHaveLength(0);
  });
});

describe("C4 · The ⌄ button, the row link, the sort menu and the note", () => {
  it("⌄ opens and closes the sentence under its row (keyboard too); the company's own row has no button", () => {
    ui(DATA);
    expect(row("RELIANCE").querySelector("button")).toBeNull();
    const x = screen.getByRole("button", { name: "Compare Indian Oil Corporation Ltd with Reliance" });
    const p = document.getElementById(x.getAttribute("aria-controls")!)!;
    expect(x.getAttribute("aria-expanded")).toBe("false"); expect(p.hidden).toBe(true);
    expect(p.textContent).toMatch(/^Against RelianceIndian Oil Corporation is 11% of Reliance's market value/);
    x.focus(); fireEvent.click(x);                                    // a button's Enter and Space reach React as a click
    expect(x.getAttribute("aria-expanded")).toBe("true"); expect(p.hidden).toBe(false);
    fireEvent.click(x);
    expect(x.getAttribute("aria-expanded")).toBe("false"); expect(p.hidden).toBe(true);
    expect(x.tagName).toBe("BUTTON"); expect(x.closest("a")).toBeNull();      // never a button inside a link
  });
  it("the company name is the row's link; the sort menu gains Prism, Short term and Long term", () => {
    ui(DATA);
    expect([...document.querySelectorAll("a.pc54-go")].map((a) => a.getAttribute("href"))).toEqual(["/stocks/IOC", "/stocks/BPCL", "/stocks/HINDPETRO", "/stocks/MRPL", "/stocks/CHENNPETRO"]);
    const sel = screen.getByRole("combobox", { name: /Sort the peers by/ });
    expect([...sel.querySelectorAll("option")].map((o) => o.textContent).slice(0, 3)).toEqual(["Prism Fundamental", "Short term", "Long term"]);
    fireEvent.change(sel, { target: { value: "st" } });
    expect([...document.querySelectorAll("a.pc54-go")].map((a) => a.getAttribute("href"))).toEqual(["/stocks/HINDPETRO", "/stocks/BPCL", "/stocks/IOC", "/stocks/MRPL", "/stocks/CHENNPETRO"]);
    fireEvent.change(sel, { target: { value: "prism" } });
    expect(document.querySelector("a.pc54-go")!.getAttribute("href")).toBe("/stocks/IOC");
  });
  it("the note says what Prism and the technical views are, with their dates; it describes and never advises", () => {
    ui(DATA);
    // task #725 (change 29): the source note is behind a grey dot; the dot opens it. Change 50: the dot sits in the table's top row with the sort control
    fireEvent.click(document.querySelector(".pc54-top .dn-dot")!);
    const note = document.querySelector(".pc54-foot")!.textContent! + " " + document.querySelector(".dn-pop")!.textContent!;
    expect(note).toContain("Fundamental is Prism Fundamental, the figure on each company's own page (as of 2 Dec 2026, 00:39 IST). Short term and Long term are FinLit's technical views, −100 to +100, as of 30 Nov 2026.");
    expect(note).toContain("Describes; not a recommendation.");
    expect(note).not.toMatch(/\b(buy|sell|hold|target|best)\b/i);
    expect(istStamp("2026-12-01T19:09:34+00:00")).toBe("2 Dec 2026, 00:39 IST");
    expect(screen.getByText("FinLit's screener figures of 1 Dec 2026.")).toBeTruthy();   // change 50: the date line is inside the dot
  });
});

describe("D1 · Nothing else is asked for these figures", () => {
  it("the table never asks for the screener list or the batched Prism Fundamental scores; the page's peers section reads them from the peers answer", async () => {
    ui(DATA);
    await new Promise((r) => setTimeout(r, 400));
    expect(asked.filter((p) => /screener\/universe|prism\/scores/.test(p))).toEqual([]);
    const pb = read("stock/pack/PeerBoxes.tsx"), s3 = read("stock/Sections3.tsx");
    expect(pb).not.toMatch(/useUniverse|usePrismScores|usePlanPrism/); expect(s3).not.toMatch(/usePlanPrism\(/);
    expect(s3).toContain("data={p} showScores={model === \"prism\"}");
  });
});

describe("D2 · A Prism Fundamental score is coloured by its word", () => {
  it("Strong and Healthy green, Average amber, Weak and Poor red, grey without a score; the stored label wins", () => {
    expect([80, 66.7, 65, 64.9, 50, 49.9, 30].map((v) => prismWordBand(v))).toEqual(["hi", "hi", "hi", "mid", "mid", "lo", "lo"]);
    expect(prismWordBand(66.7, "HEALTHY")).toBe("hi"); expect(prismWordBand(71.6, "HEALTHY")).toBe("hi"); expect(prismWordBand(null)).toBe("na");
    expect(PRISM_LEGEND.map((l) => l.rule)).toEqual(["Strong or Healthy, 65 or more", "Average, 50 to 64", "Weak or Poor, under 50", "not enough data"]);
  });
  it("the header badge and the six dots: BPCL's Healthy 66.7 is green like MRPL's Healthy 71.6 (before: amber and green)", () => {
    const at = (final: number, word: string) => badgeView("gold", false, { kind: "report", final, word, status: "RATED" });
    expect(at(66.7, "Healthy")).toMatchObject({ kind: "prism", band: "hi" });
    expect(at(71.6, "Healthy")).toMatchObject({ kind: "prism", band: "hi" });
    expect(at(57.3, "Average")).toMatchObject({ kind: "prism", band: "mid" });
    const dots = goldDots({ kind: "report", final: 66.7, word: "Healthy", status: "RATED", parts: { fundamental: 68, valuation: 52, quality: 81, risk: 40 } })!;
    expect(dots.slice(0, 4).map((d) => d.band)).toEqual(["hi", "mid", "hi", "lo"]);
    expect(dots[0].label).toBe(`${dots[0].name} 68: green, healthy`);   // the dot says its colour and its word, and they agree
  });
  it("chips and rows elsewhere follow the same rule", () => {
    expect(scoreView({ rated: true, final: 66.7, label: "HEALTHY", status: "RATED", parts: null, shortTerm: { score: null, word: "" }, longTerm: { score: null, word: "" } }).band).toBe("hi");
    expect(rowView({ prism_final: 66.7, prism_label: "HEALTHY" }).band).toBe("hi");
    expect(rowView({ prism_final: 57.3, prism_label: "AVERAGE" }).band).toBe("mid");
  });
});

describe("C6 / C7 · The light amber chip and the dark edges (the items PR A left to this table)", () => {
  it("light: the amber chip uses the 4.8:1 token; dark: the rank tiles and peer boxes take the page frame, the company's own gold box keeps its edge", () => {
    const css = read("stock/pack/peers502.css"), tokens = read("styles/ui-tokens.css"), prA = read("styles/task502a.css");
    expect(tokens).toMatch(/:root\[data-theme="light"\] \{[^}]*--ui-cr-ink-amber: #8A5A10;/);                       // PR A's light amber, 4.8:1
    expect(css).toContain(':root[data-theme="light"] .pc54 .pc54-tc b.tc.tc-side { --c: var(--ui-cr-ink-amber); }');
    expect(css).toContain(':root:root[data-theme="dark"] .co-report .pc54 .pc54-pz > li.pc54-li:not(.me) { border-color: var(--frame); }');
    expect(prA).toMatch(/\.co-report \{ --frame: var\(--ui-cr-frame\); \}/);                                         // --frame is the page frame there
    expect(prA).toMatch(/\.co-report :is\(\.pc54-t,/);                                                                 // and the rank tiles get it from PR A
  });
});
