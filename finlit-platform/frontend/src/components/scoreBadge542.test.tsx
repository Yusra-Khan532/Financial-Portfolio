// @vitest-environment jsdom
// Task #542 (dev pack 5.4.2), the "prism" batch: items 52 to 57. One test (or more) per point.
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { render, cleanup } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import { FundScoreBadge, PrismBadge, fundBadgeParts, prismBadgeParts, sentenceWord, wholeScore } from "./ScoreBadge";
import { OwnModelMark, OWN_MODEL } from "./OwnModelMark";
import { badgeView } from "../lib/scoreBands";
import { ScoreBadge } from "../stock/HeaderScore";
import { RatingCell } from "../stock/Hero";
import { FADE_MS, LOGO_FADE_MS } from "../lib/splash";

const ROOT = resolve(__dirname, "..") + "/";
const read = (p: string) => readFileSync(join(ROOT, p), "utf8");
const code = (p: string) => read(p).split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).join("\n");
const files = (dir: string): string[] => readdirSync(dir).flatMap((n) => { const p = join(dir, n); return statSync(p).isDirectory() ? (n === "__fixtures__" ? [] : files(p)) : /\.(tsx?|js)$/.test(n) && !/\.test\./.test(n) ? [p] : []; });
afterEach(cleanup);

describe("item 54: one score badge for FinLit Prism and the Mutual Fund Score", () => {
  it("the number first, a whole number, then the word in sentence case, coloured by its band", () => {
    const { container } = render(<PrismBadge score={57.9} label="AVERAGE" />);
    const b = container.querySelector(".sbx")!;
    expect(b.textContent).toBe("58Average");
    expect(b.getAttribute("data-band")).toBe("mid");
    expect(b.getAttribute("aria-label")).toBe("FinLit Prism 58 out of 100: Average");
    expect(b.querySelector(".sbx-of")).toBeNull();                                   // "/100" only where there is room
    cleanup();
    expect(render(<PrismBadge score={57.9} label="AVERAGE" of100 />).container.textContent).toBe("58/100Average");
  });
  it("the word sets the colour (task #502 D2): Healthy 66.7 is green like Strong; Weak is red", () => {
    expect(prismBadgeParts(66.7, "HEALTHY")).toEqual({ n: 67, word: "Healthy", band: "hi" });
    expect(prismBadgeParts(86.4, "STRONG")).toEqual({ n: 86, word: "Strong", band: "hi" });
    expect(prismBadgeParts(37.5, "WEAK")).toEqual({ n: 38, word: "Weak", band: "lo" });
  });
  it("a whole number never crosses its word's edge: 79.6 Healthy reads 79, not 80 beside Strong", () => {
    expect(prismBadgeParts(79.6, "HEALTHY").n).toBe(79);
    expect(wholeScore(64.7, "Average", (x) => (x >= 65 ? "Healthy" : "Average"))).toBe(64);
    expect(wholeScore(64.2, "Average", (x) => (x >= 65 ? "Healthy" : "Average"))).toBe(64);
  });
  it("sentence case for every stored form of the word", () => {
    expect(["STRONG", "strong", "Strong", "NOT_RATED"].map(sentenceWord)).toEqual(["Strong", "Strong", "Strong", "Not rated"]);
    expect(sentenceWord("")).toBeNull();
  });
  it("the Mutual Fund Score uses the same badge, its colours from lib/mfScore bandOf", () => {
    const { container } = render(<FundScoreBadge score={72.4} label="Healthy" size="sm" />);
    expect(container.textContent).toBe("72Healthy");
    expect(container.querySelector(".sbx")!.getAttribute("data-band")).toBe("hi");
    expect(fundBadgeParts(59.1, "Average")).toEqual({ n: 59, word: "Average", band: "mid" });
    expect(fundBadgeParts(40, null)).toEqual({ n: 40, word: "Weak", band: "lo" });
  });
  it("no place keeps its own form: the old Prism figures (toFixed(1) beside the word, the capital word) are gone from the places the item lists", () => {
    for (const f of ["components/screener/cells.tsx", "superinvestors/parts.tsx", "pages/Research.tsx", "pages/Compare.tsx", "components/dashboard/MyStocks.tsx", "stock/HeaderScore.tsx", "stock/Hero.tsx"])
      expect(code(f), f).toContain("PrismBadge");
    for (const f of ["pages/FundScoreScreener.tsx", "mf/pack/MfFunds.tsx", "mf/ScoreCell.tsx", "components/dashboard/MyStocks.tsx"])
      expect(code(f), f).toContain("FundScoreBadge");
    // task #548: the compare page follows its design pack (FinLit-MF-Compare): the score with one decimal and its label chip, since the table ranks and
    // subtracts the stored figure; it never shows the old capital word or an estimate
    expect(code("mf/compare548/Matrix.tsx")).toMatch(/nf\(f\.score\.v!, 1\)/);
    expect(code("landing/r926/page.html")).not.toMatch(/>57\.9<|>59\.0</);
  });
});

describe("item 52: signed out or on Free, the company report's first box is a locked teaser, never a dash", () => {
  const teaser = (html: string) => {
    expect(html).toContain("FinLit Prism · Gold");
    for (const w of ["Strong", "Healthy", "Average", "Weak", "Poor"]) expect(html).toContain(w);
    expect(html).toContain("See what it says"); expect(html).toContain('href="/plans"');
    expect(html).not.toContain("—");
  };
  it("the open example company (the server refuses Prism to a visitor: kind locked) shows the teaser", () => {
    expect(badgeView("gold", false, { kind: "locked" })).toEqual({ kind: "locked" });
    teaser(renderToStaticMarkup(<MemoryRouter><ScoreBadge view={badgeView("gold", false, { kind: "locked" })} symbol="RELIANCE" /></MemoryRouter>));
  });
  it("the header's first box on Free and Silver shows the teaser; Gold sees its score", () => {
    const S = {} as never;
    for (const plan of ["basic", "silver"] as const) teaser(renderToStaticMarkup(<MemoryRouter><RatingCell s={S} effPlan={plan} seesAll={false} prismIn={{ kind: "loading" }} /></MemoryRouter>));
    const g = renderToStaticMarkup(<MemoryRouter><RatingCell s={S} effPlan="gold" seesAll={false} prismIn={{ kind: "report", final: 81.2, word: "Strong", status: "RATED", parts: {} } as never} /></MemoryRouter>);
    expect(g).toContain('aria-label="FinLit Prism 81.2 out of 100: Strong"');   // task #660 (13-4): the company report's header shows one decimal, as its ring expect(g).not.toContain("See what it says");
  });
  it("Compare the plans goes to /plans: no link anywhere goes to /pricing", () => {
    const hits = files(ROOT).filter((f) => /["'`]\/pricing\b/.test(readFileSync(f, "utf8").split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l) && !/Navigate|path=/.test(l)).join("\n")));
    expect(hits.map((f) => f.replace(ROOT, ""))).toEqual([]);
    expect(code("stock/StockPage.tsx")).toMatch(/to="\/plans"[^>]*>Compare the plans|Compare the plans/);
  });
});

describe("item 53: the locked advanced-screener sample table has fixed column widths", () => {
  it("its own table class (not the results table's .sx-t, whose 40px first-column rule squeezed the names), a colgroup and table-layout: fixed", () => {
    const up = code("components/screener/AdvancedUpgrade.tsx");
    expect(up).not.toMatch(/className="[^"]*\bsx-t\b/);
    expect(up).toContain("sxe-t"); expect(up).toContain("<colgroup>");
    const css = read("styles/scorescreen.css");
    expect(css).toMatch(/\.sx-ex \.sxe-t \{[^}]*table-layout: fixed/);
    expect(css).toMatch(/\.sx-ex \.sxe-t[^{]*\{[^}]*text-overflow: ellipsis/);
  });
});

// Task #555 (advanced-screener v6, A4/A8) names the Prism score column "Prism Fundamental"; the pack's own words for its Prism change column say how that
// score moved. These two descriptions are the only place the phrase may appear.
const PACK_555 = ["Prism Fundamental score moved in the last month", "Prism Fundamental score moved over the last month"];
// task #753: the Sector Pulse and Sector Rotation packs of 17 Dec 2026, word for word (02 texts and the preview's Standout stocks note)
const PACK_753 = ["its Prism Fundamental score and its technicals", "Prism Fundamental score: a price flag says nothing about the business"];
// task #929: the portfolio pages' packs of 25 Dec 2026, word for word (02 texts: the part of each company and the peers' trend notes)
const PACK_929 = ["a name is its Prism Fundamental score", "Listed abroad, so they have no Prism Fundamental score.", "listed abroad, so they have no Prism Fundamental score", "Companies listed abroad have no Prism Fundamental score.", "The number beside a name is its Prism Fundamental score"];
// task #957: the My investments report's pack of 29 Dec 2026, word for word (02 texts; its decision 5: FinLit Prism is the whole, its number Prism Fundamental)
const PACK_957 = ["The Prism Fundamental score of each share, its four parts and the price trends", "The Prism Fundamental score of each share, weighted by what you hold of it.", "The Prism Fundamental score reads each company’s", "by Prism Fundamental score", "One of the four parts of the Prism Fundamental score.", "Higher is steadier. Part of the Prism Fundamental score."];
describe("item 55: one name per model", () => {
  it("no visible string calls FinLit Prism a 'Fundamental rating', 'Prism rating', 'Prism Fundamental score' or 'Cumulative fundamental score'", () => {
    const hits: string[] = [];
    for (const f of files(ROOT)) {
      const src = readFileSync(f, "utf8").split("\n").filter((l) => !/^\s*(\/\/|\/\*|\*)/.test(l)).join("\n");
      for (const m of src.matchAll(/(["'`>])([^"'`<>\n]*(Prism rating|[Ff]undamental rating|Prism Fundamental score|Cumulative fundamental score)[^"'`<>\n]*)(?=["'`<])/g)) {
        if ([...PACK_555, ...PACK_753, ...PACK_929, ...PACK_957].some((x) => m[2].includes(x))) continue;
        hits.push(`${f.replace(ROOT, "")}: ${m[2].trim().slice(0, 80)}`);
      }
    }
    expect(hits).toEqual([]);
  });
  it("the company header's label is FinLit Prism; the number is the Prism score", () => {
    expect(code("stock/Hero.tsx")).toContain('<span className="hx-k">FinLit Prism<OwnModelMark /></span>');
    expect(code("lib/scoreMoves.ts")).toContain('final: "Prism score"');
  });
  it("the fund screener is the Mutual Fund Score screener in its title and in the menu (task #544: Mutual funds, not Funds)", () => {
    expect(code("pages/FundScoreScreener.tsx")).toContain('title="Mutual Fund Score screener"');
    expect(code("components/Layout.tsx")).toContain('{ to: "/fund-score-screener", label: "Mutual Fund Score screener" }');
    expect(code("components/Layout.tsx")).not.toContain('{ to: "/fund-score-screener", label: "Mutual Fund Score" }');
  });
});

describe("item 56: the FinLit's own model mark, the same wherever either model is named", () => {
  it("one component: the px-crown the layer keeps, read out as FinLit's own model", () => {
    const { container } = render(<OwnModelMark />);
    const m = container.querySelector(".px-crown")!;
    expect(m.getAttribute("aria-label")).toBe(OWN_MODEL); expect(m.classList.contains("pxc-in")).toBe(true);
  });
  it("on the company header, the fund pages' score cards, both screeners and the fund and ETF portfolios", () => {
    for (const f of ["stock/Hero.tsx", "stock/HeaderScore.tsx", "mf/ScoreCard.tsx", "mf/ScoreCompare.tsx", "pages/FundScoreScreener.tsx", "components/screener/AdvFilterBar.tsx", "components/screener/presets/AdvScreenFilters.tsx", "components/screener/ScreenerFrame.tsx", "mf/pack/MfTop.tsx"])
      expect(code(f), f).toContain("OwnModelMark");
    expect(code("pages/AdvancedScoreScreener.tsx")).toMatch(/g: "prism"[^\n]*own: true/);
  });
});

describe("item 57: home, the first second", () => {
  it("the logo fades out first, and only then the cover over the page, so the logo never sits over the headline", () => {
    const css = read("styles/logo-loader.css");
    expect(css).toMatch(/#ll-boot \.ll-stack \{ transition: opacity \.2s ease; \} #ll-boot\.ll-out \.ll-stack \{ opacity: 0; \}/);
    expect(css).toMatch(/#ll-boot \{ transition: opacity \.25s ease \.2s; \}/);      // the cover waits for the logo
    expect(LOGO_FADE_MS).toBe(200); expect(FADE_MS).toBe(450);                       // removed only after both
  });
  it("the hero starts at the top of the first screen, not in its middle", () => {
    const css = read("landing/golive.css");
    expect(css).not.toMatch(/main \.hh \.hh-top\.lp-fill \{[^}]*justify-content: center/);
    expect(css).toMatch(/main \.hh \.hh-top\.lp-fill \{[^}]*justify-content: flex-start!important/);
  });
});
