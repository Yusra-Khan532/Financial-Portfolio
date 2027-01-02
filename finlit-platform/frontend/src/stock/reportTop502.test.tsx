// Task #502, Part D (developer file 44, 2 Dec 2026), R2: the section bar marks the section on screen. The tops below are the live page's own
// (RELIANCE, 1440 x 900, 3 Dec 2026, a section's top placed 300 px down): the old rule (a top above 230 px) marked the previous section every time,
// "on DuPont it shows Ratios, on Peers it shows Shareholding".
// Task #532 (developer file 44c, 4 Dec 2026) undoes R1 (the five-line summary, "01 At a glance") and R3 (the order) and keeps R2: see the tests below.
import { existsSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { activeSection } from "../lib/scrollSpy";
import { HEADING, NAV, sectionNo } from "../lib/sectionNav";

const page = readFileSync(join(__dirname, "StockPage.tsx"), "utf8");
const hero = readFileSync(join(__dirname, "Hero.tsx"), "utf8");
const prism = readFileSync(join(__dirname, "PrismCompare.tsx"), "utf8");

describe("R2: the section bar marks the section on screen", () => {
  const LAND = Number(/export const LAND = (\d+);/.exec(page)![1]);
  // a section whose top sits 300 px down, with the one before it ending above
  const at300 = (prev: string, cur: string) => [{ id: prev, top: -900 }, { id: cur, top: 300 }, { id: "next", top: 1400 }];
  it("on DuPont it shows DuPont, on Peers it shows Peers (the old 230 px line showed Ratios and Shareholding)", () => {
    expect(activeSection(at300("ratios", "dupont"), LAND, 900)).toBe("dupont");
    expect(activeSection(at300("ownership", "peers"), LAND, 900)).toBe("peers");
    const old = (t: { id: string; top: number }[]) => t.filter((x) => x.top < 230).pop()?.id;
    expect(old(at300("ratios", "dupont"))).toBe("ratios");   // the fault the team saw, kept as a check of the old rule
  });
  it("a section a click lands under the bar is the marked one; one still well below the line is not", () => {
    expect(activeSection([{ id: "price", top: -200 }, { id: "notes", top: LAND }], LAND, 900)).toBe("notes");
    expect(activeSection([{ id: "price", top: -200 }, { id: "notes", top: 700 }], LAND, 900)).toBe("price");
  });
  it("the page uses the reading line, and a click lands a heading at LAND", () => {
    expect(page).toContain("setActive(activeSection(tops, LAND, innerHeight)");
    expect(page).not.toContain("getBoundingClientRect().top < 230");
    expect(page).toContain("scrollY - LAND");
  });
  it("in the new order too, each section on screen is the marked one, from Company to Discussions", () => {
    const ids = NAV.map(([id]) => id);
    ids.forEach((id, i) => {
      const tops = ids.map((x, j) => ({ id: x, top: (j - i) * 800 + 200 }));   // section i sits 200 px down, the one before ended above
      expect(activeSection(tops, LAND, 900)).toBe(id);
    });
  });
});

describe("task #532 P3: the order, Scores unnumbered above the bar, then 01 Company to 17 Discussions", () => {
  // the developer file's P3 table, word for word: id, number, the bar's label, the heading on the page
  const want = [
    ["business", "01", "Company", "Company description"],
    ["notes", "02", "Strengths & weaknesses", "Strengths and weaknesses"],
    ["price", "03", "Price", "Price, technicals and returns"],
    ["quarter", "04", "Quarter", "Latest quarterly results"],
    ["financials", "05", "Financials", "Profit & loss, balance sheet and cash flow"],
    ["trends", "06", "Trends", "Sales, profit and cash over the years"],
    ["forecast", "07", "Forecast", "Forecast of sales, profit and EPS"],
    ["segments", "08", "Segments", "Revenue by business segment"],
    ["ratios", "09", "Ratios", "Financial ratios and history"],
    ["dupont", "10", "DuPont analysis", "DuPont analysis"],
    ["earnings", "11", "Earnings & cash", "Earnings quality and cash conversion"],
    ["dividends", "12", "Dividends", "Dividends and history"],
    ["ownership", "13", "Shareholding", "Shareholding pattern"],
    ["peers", "14", "Peers", "Comparison with peers"],
    ["sector", "15", "Industry", "Industry analysis"],
    ["macro", "16", "Macro", "Macro impact on the sector"],
    ["news", "17", "News & filings", "News and filings"],
    ["community", "18", "Discussions", "Community discussions"],
  ] as const;
  it("the bar: Scores first and unnumbered, then 01 to 18 with no gaps", () => {
    expect(NAV[0][0]).toBe("prism");
    expect(sectionNo("prism")).toBeFalsy();
    expect(NAV.slice(1).map(([id]) => [id, sectionNo(id)])).toEqual(want.map(([id, no]) => [id, no]));
  });
  it("the bar labels and the headings are the table's, word for word", () => {
    const label = Object.fromEntries(NAV.map(([id, l]) => [id, l]));
    expect(want.map(([id]) => [label[id], HEADING[id]])).toEqual(want.map(([, , l, h]) => [l, h]));
    expect(label.prism).toBe("Scores");
  });
  it("the page draws the sections in this order", () => {
    const at = (id: string) => page.indexOf(`foldOf("${id}")`);
    const drawn = want.map(([id]) => id).filter((id) => at(id) >= 0);   // DuPont and Earnings sit inside the Ratios fold
    expect(drawn.map(at)).toEqual([...drawn.map(at)].sort((a, b) => a - b));
    expect(drawn).toEqual(["business", "notes", "price", "quarter", "financials", "trends", "forecast", "segments", "ratios", "dividends", "ownership", "peers", "sector", "macro", "news", "community"]);
  });
  it("Financials is an ordinary section again (R3's closed-by-default Financials is undone)", () => {
    expect(page).not.toMatch(/finOpen|fin502/);
  });
  it("the Prism card carries no section number", () => {
    expect(prism).not.toMatch(/className="dk-no"|sectionNo/);
    expect(prism).not.toContain("task502top.css");
  });
});

describe("task #532 P1 and P2: no \"01 At a glance\", no Community strip under the header", () => {
  it("the summary and its code are gone", () => {
    expect(NAV.some(([id]) => id === "summary")).toBe(false);
    expect(page).not.toMatch(/ReportSummary|id="summary"|"#summary"/);
    expect(hero).not.toMatch(/\{summary\}|summary\?:/);
    for (const f of ["ReportSummary.tsx", "../lib/reportSummary.ts", "../styles/task502top.css"]) expect(existsSync(join(__dirname, f))).toBe(false);
  });
  it("the Community strip is gone; 17 Discussions on the bar still leads to the discussions", () => {
    expect(page).not.toContain("CommunityStrip");
    expect(readFileSync(join(__dirname, "CommunitySection.tsx"), "utf8")).not.toMatch(/export function CommunityStrip|className="fo-strip/);
    expect(page).toContain('foldOf("community")');
  });
});
