// @vitest-environment jsdom
// Task #660, the list of 27 Dec 2026: the points that need no new design, one test each (the search points are in lib/searchPanel750.test.ts).
import { whole } from "./pages/Compare";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ADDED, NewTag, tagShows, type Feature } from "./components/NewTag";
import { COMPANIES_TEXT } from "./lib/companyCount";
import { shownTier } from "./components/PlanLock";
import { VIX_NOTE } from "./lib/fdMarket";
import { folios } from "./lib/mfInsights";
import { providerWords } from "./lib/prism";
import { EMPTY_LIST, emptyText } from "./lib/watchlistPack";
import { STATS } from "./lib/platformTools";
import { withFigures } from "./landing/r926/figures";

const src = (f: string) => readFileSync(join(__dirname, f), "utf8");
const files = (d: string): string[] => readdirSync(join(__dirname, d)).flatMap((n) => { const p = join(d, n); return statSync(join(__dirname, p)).isDirectory() ? files(p) : [p]; });
const code = files(".").filter((f) => /\.(tsx?|js|html)$/.test(f) && !/\.test\.|__fixtures__|[\\/]fixtures[\\/]/.test(f));

describe("task #660, 27 Dec 2026", () => {
  it("A2: the fund page's name and section titles are in Source Serif", () => {
    expect(src("styles/mfreport546.css")).toContain(".msr h1, .msr h2, :root main .msr h1, :root main .msr h2 { font-family: var(--serif);");
    expect(src("styles/mfreport546.css")).toMatch(/\.msr \.msr-hid h1\.ui-title \{ font-family: var\(--serif\)/);
  });
  it("A4: a signed-in member's start button is hidden on a phone only; the door to the dashboard stays", () => {
    expect(src("landing/r926/Landing926.tsx")).toContain('toggleAttribute("data-member", member !== null)');
    expect(src("landing/r926/views.css")).toMatch(/@media \(max-width: 760px\) \{\s*html:where\(\.lp926\) body main \.hh\[data-member\] \.hh-go \{ display: none; \}/);
    expect(src("landing/r926/Landing926.tsx")).toContain("Continue to your dashboard");
  });
  it("A9: India VIX has one note, on Markets today and on both Dashboard places", () => {
    expect(VIX_NOTE).toBe("India's fear gauge: expected Nifty swing over the next 30 days.");
    for (const f of ["pages/MarketsToday.tsx", "components/dashboard/fd/Market.tsx", "components/dashboard/fd/Brief.tsx"]) expect(src(f), f).toMatch(/VIX_NOTE\b[^;]*[})]/);
  });
  it("B5: on Market events the announcement's text has the widest column", () => {
    const css = src("styles/market-events.css");
    expect(css).toContain(".mke .mk-tw table.mk-ann { table-layout: fixed; }");
    expect(css).toMatch(/mk-ann:has\(\.mk-cat\) th:nth-child\(3\) \{ width: 17%; \}/);   // 22 + 17% and 196 px for the others: the text keeps about half
  });
  it("B7: while a filter is searched for, the blocks between the box and the matches are hidden", () => {
    expect(src("pages/ScreenerPro.tsx").match(/hidden=\{finding\}/g)).toHaveLength(5);
    expect(src("styles/task364.css")).toContain(".wrap.ssw :is(.srt-grp, .ssw-start, .srt-quick)[hidden] { display: none; }");
  });
  it("C5: folio counts read Cr, as every amount does", () => expect(folios(289_600_000)).toBe("28.96 Cr"));
  it("C5: no page or article writes an amount in cr", () => { for (const f of code) expect(src(f).match(/[0-9] cr\b.{0,20}/)?.[0], f).toBeUndefined(); });
  it("C7: one company count in words, from one place", () => {
    expect(STATS.find((s) => s.label === "Listed companies")!.value).toBe(COMPANIES_TEXT);
    expect(withFigures("{{COMPANIES}}")).toBe(COMPANIES_TEXT);
    for (const f of code) expect(src(f), f).not.toMatch(/5,[78]00\+/);
    expect(src("content/aboutQuestions.json")).toContain(`${COMPANIES_TEXT} listed companies`);
  });
  it("C10: a New tag shows for 14 days from the day its feature was added, then goes; none is written without a day", () => {
    const at = (d: string) => Date.parse(d + "T12:00:00+05:30");
    for (const k of Object.keys(ADDED) as Feature[]) {
      expect(tagShows(k, at("2026-12-11")), k).toBe(true); expect(tagShows(k, at("2026-12-25")), k).toBe(true); expect(tagShows(k, at("2026-12-26")), k).toBe(false);
    }
    const { container } = render(<NewTag of="breadth" className="p2-new" />);
    expect(container.innerHTML).toBe("");
    for (const f of code) expect(src(f), f).not.toMatch(/className="p[12]t?-new"[^>]*>New</);
  });
  it("D: no page a member or visitor reads names the provider; its record texts are reworded too", () => {
    for (const f of ["pages/Premium.tsx", "pages/Markets.tsx", "pages/Superinvestors.tsx", "ipoDashboard/HelpSection.tsx", "ipoDashboard/content.ts", "content/pageFaqs.ts", "components/prism/pzr/Landing.tsx", "components/prism/pzr/Factors.tsx"])
      expect(src(f).replace(/^\s*(\/\/|\*|\/\*).*$/gm, ""), f).not.toMatch(/FinEdge(?!"\))/);
    expect(providerWords("Each is read against FinEdge's list of similar companies.")).toBe("Each is read against the data provider's list of similar companies.");
    render(<p>{providerWords("FinEdge")}</p>);
    expect(screen.getByText("The data provider")).toBeTruthy();
  });
  it("B9: a plan without watchlists reads which plan brings them, in the box and in the empty list", () => {
    expect(emptyText(0)).toBe("This list is empty. Watchlists come with Gold.");
    expect(emptyText(15)).toBe(EMPTY_LIST);
    expect(src("styles/watchlist-pack.css")).toContain(".wp-add input { width: 320px;");   // the sentence fits the box
  });

  it("L: with All pages open the News reader moves below the list, a blank Tone column goes, and Discover's tabs keep their words", () => {
    const css = src("newsFilings/news-filings-752-site.css"), d7 = src("styles/discover715.css");
    expect(css).toMatch(/min-width:861px\) and \(max-width:1500px\) \{\n {2}\.nv-shell:has\([^{]*\.nv-all:not\(\.is-float\)\) [^{]*\.ws2 \{ flex-wrap: wrap; \}/);
    expect(css).toMatch(/\.mid\.notone :is\(\.colh > span:first-child, \.fx > \.fc:first-child\) \{ display: none; \}/);
    expect(src("newsFilings/NewsFilingsPage.tsx")).toContain('(noTone ? " notone" : "")');
    expect(d7).toContain(".d715 .d7-tab { flex: 1 1 auto;");
    expect(d7).toMatch(/\.nv-all:not\(\.is-float\)\) \.d715 \.d7-tcap \{ display: none; \}/);
  });
  it("C7: every page's count of listed companies is the screener's, and the Dashboard leaves out a listing that no longer trades", () => {
    expect(src("lib/headFigures.ts")).toMatch(/label: "Companies listed", value: count\(q, \(d\) => d\.listed\)/);
    expect(src("components/dashboard/fd/Market.tsx")).toContain("every.filter((r) => !r.not_trading)");
    expect(src("pages/Companies.tsx")).toContain("of them no longer trade, or have no recent price");
  });
  it("B7: the day's change is written once when it has its own column", () => {
    const p = src("pages/ScreenerPro.tsx");
    expect(p).toContain('d != null && !shown.includes("ret_1d")');
    expect(p).toContain('k === "price" && shown.includes("ret_1d") ? "₹"');
  });
  it("B5: a long company name or category wraps in its own column", () => {
    expect(src("styles/market-events.css")).toMatch(/table\.mk-ann td:nth-child\(2\) \{ white-space: normal; overflow-wrap: anywhere; \}/);
  });

  it("C11: Compare reads a Prism part as a whole number", () => {
    expect([68.37, 44.52, 81.91, 0, null, undefined].map(whole)).toEqual(["68", "45", "82", "0", "—", "—"]);
  });

  it("B2: one lock card everywhere, and no button promises a plan that cannot be bought yet", () => {
    expect((["silver", "equity", "combined", "gold", "platinum"] as const).map(shownTier)).toEqual(["gold", "gold", "gold", "gold", "platinum"]);   // plans that are gone: their locks read Gold
    expect(src("components/PlanLock.tsx")).toContain("<PlanButton tier={tier}");   // task #961: "Notify me" and its one email, or "Unlock with Gold" once plans are on sale
    for (const f of code.filter((x) => !/Plan(Lock|Button)\.tsx$/.test(x))) {
      expect(src(f).replace(/\/\*[\s\S]*?\*\/|\/\/.*$/gm, ""), f).not.toMatch(/Unlock with/);
      expect(src(f), f).not.toMatch(/className="(?:[^"]* )?(?:lock-card|pm-lock|msr-locked|psx-lock|dw-lock)[ "]/);
    }
    expect(src("pages/Account.tsx")).toContain("To hear when {planName(want)} opens, press");
  });
  it("B10: in the chart builder the plot comes before its settings, and saving and sharing are behind one button", () => {
    const s = src("pages/GraphStudio.tsx"), at = (t: string) => { const i = s.indexOf(t); expect(i, t).toBeGreaterThan(-1); return i; };
    expect(at('className="gx-body"')).toBeLessThan(at('className="gx-legend"'));
    expect(at('className="gx-body"')).toBeLessThan(at('className="gx-set"') + 1);
    for (const t of ["onClick={copy}", 'className="gx-yr"', "gx-bar gx-views"]) expect(at(t)).toBeGreaterThan(at('id="gx-more"'));
    expect(s).toContain('aria-expanded={more} aria-controls="gx-more"');
  });
});
