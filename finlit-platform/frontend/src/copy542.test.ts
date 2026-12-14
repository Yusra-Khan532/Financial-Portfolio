// Task #542, batch "copy": wording fixes that live in page source. Each test names its checklist item; the old text is gone from the source that
// drew it and the new text is there. Behaviour (helpers, rendering) is tested next to the code it belongs to.
import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { pairNumbers } from "./lib/advanced";

const src = (p: string) => readFileSync(new URL(p, import.meta.url), "utf8");

describe("task #542 copy batch", () => {
  it("item 8: the Company report hub has no 'now at the top of your dashboard' notice", () => {
    const s = src("./pages/Research.tsx");
    expect(s).not.toContain("are now at the top of your");
    expect(s).not.toContain("MarketLink");
  });

  it("item 9a: FinEdge, the third-party data provider, stays named where the data agreement needs it", () => {
    for (const f of ["./components/prism/pzr/Landing.tsx", "./pages/Premium.tsx"]) {
      expect(src(f), f).toContain("FinEdge's list of similar companies");
      expect(src(f), f).not.toMatch(/FinLit's list of similar companies/);
    }
    // task #726 (change 3): inside the Prism report itself the provider is named one way, "the data provider", as the rest of the report says
    for (const f of ["./components/prism/pzr/Factors.tsx", "./components/prism/pzr/Health.tsx"]) {
      expect(src(f), f).toContain("the data provider's list of similar companies");
      expect(src(f), f).not.toMatch(/FinLit's list of similar companies/);
    }
    expect(src("./ipoDashboard/HelpSection.tsx")).toContain('" (issue facts via FinEdge)"');   // IPO (task #716: the source card)
    expect(src("./pages/Markets.tsx")).toContain('Source: {data?.provider || "FinEdge"}');   // market events
  });
});

describe("task #542 item 26: the correlation checks are numbered 1, 2, 3 in the order shown", () => {
  it("numbers follow the list, not the catalogue's ids", () => {
    const n = pairNumbers([{ id: "1.2" }, { id: "1.9" }, { id: "1.13" }, { id: "1.19" }, { id: "1.17" }, { id: "1.1" }]);
    expect([...n.values()]).toEqual([1, 2, 3, 4, 5, 6]);
    expect(n.get("1.13")).toBe(3);
  });
  it("the picker shows the number, never the catalogue id", () => {
    const s = src("./pages/AdvancedCharts.tsx");
    expect(s).toContain("{no.get(p.id)}. {pairLabel(p)}");
    expect(s).toContain('<span className="adv-pid">{no.get(p.id)}</span>');
    expect(s).not.toMatch(/\{p\.id\} \{pairLabel\(p\)\}|>\{p\.id\}<\/span>|\{a\.id\} \{a\.xLabel\}/);
  });
});

describe("task #542 item 27: All tools tiles carry one line of description", () => {
  it("each tile shows the menu's own line (lib/nav.ts sub), in full (task #631 T1: it is no longer cut to one line)", () => {
    expect(src("./pages/AllTools.tsx")).toContain('{it.sub && <small className="atl-s" title={it.sub}>{it.sub}</small>}');
    const css = src("./styles/all-tools.css");
    const rule = css.match(/\.atl-s \{[^}]*\}/)![0];
    expect(rule).not.toMatch(/nowrap|text-overflow|overflow: hidden|line-clamp/);
  });
});

describe("task #542 item 31: a tab's count is a pill after a space", () => {
  it("Discover's view tabs and its Portfolio / Watchlist tabs (and the News tabs, same cause) read 'Portfolio 114', not 'Portfolio114'", () => {
    // task #715: the Discover pack's tab box and Your names bar (components/discover/v715)
    expect(src("./components/discover/v715/Shell.tsx")).toContain('{l} <small>{inGroup(count)}');
    const v = src("./components/discover/v715/Names.tsx");
    expect(v).toContain('Portfolio {inGroup(port.total)}');
    expect(v).toContain('Watchlist {inGroup(watch.total)}');
    expect(src("./pages/News.tsx")).not.toMatch(/(All|\{l\})<span>\{nf/);
    expect(src("./pages/NewsJournal.tsx")).not.toMatch(/(All|\{r\})<span>\{nf/);
    expect(src("./discovery/discover.css")).toMatch(/\.dsc-seg \.n \{ display: inline-block;[^}]*border-radius: var\(--ui-r-pill\);/);
  });
});

describe("task #542 items 32-33", () => {
  // Task #714 (13 Dec 2026): the "Deck wall" design pack draws "Time not in filing" on each card on purpose (its DESIGN-SPEC, Deck card: "Meta ...
  // 'SYMBOL · 4:00 pm IST', or 'Time not in filing' when the filing has no time"), short in place of the long sentence; the server's reason stays the tooltip.
  it("item 32 (as the task #714 pack draws it): Concall monitor shows the short 'Time not in filing' with the server's reason as its tooltip, not the long sentence", () => {
    const s = src("./concallMonitor/DeckWall.tsx");
    expect(s).toContain('const when = c.time ? `${c.time} IST` : "Time not in filing";');
    expect(s).toContain('title={c.time ? "IST, as the company\'s letter states it" : c.timeWhy}');
    expect(s).not.toContain("Time not stated in the filings");
  });
  it("item 33: FinLit Prism says 'not a recommendation' once on the first screen (the header); the disclaimer stays", () => {
    expect(src("./pages/Prism.tsx")).toContain("meta={children ? undefined : PRISM_NOTE}");
    expect(src("./components/prism/pzr/Landing.tsx")).not.toContain("PRISM_NOTE");
    expect(src("./components/prism/ReportView.tsx")).toContain("{PRISM_DISCLAIMER}");
  });
});

describe("task #542 item 64: Discover's theme cards choose the word from the number", () => {
  it("1 company · 1 more mentions it; 3 companies · 2 more mention it", async () => {
    const { alsoWords, coWord } = await import("./discovery/words");
    expect(`${coWord(1)} · ${alsoWords(1)}`).toBe("company · 1 more mentions it");
    expect(`${coWord(3)} · ${alsoWords(2)}`).toBe("companies · 2 more mention it");
    const v = src("./discovery/Views.tsx");
    expect(v).not.toMatch(/<small>companies (?!so far)|<small>companies\{/);   // "0 companies so far" is a fixed 0
    expect(v).not.toContain("more mention it` : \"\"");
    expect(src("./components/AskDiscovery.tsx")).toContain("alsoWords(t.secondary)");
  });
});

describe("task #542 line 150: Superinvestors writes a zero change without a sign", () => {
  it("0.0%, not +0.0%; 0.00 pts, not +0.00 pts", async () => {
    const { signed, ptsText } = await import("./superinvestors/parts");
    const { pts } = await import("./pages/Superinvestors");
    expect(signed(0.04)).toBe("0.0%");
    expect(signed(-0.04)).toBe("0.0%");
    expect(signed(2.36)).toBe("+2.4%");
    expect(signed(-2.36)).toBe("−2.4%");
    expect(ptsText(0.001)).toBe("0.00 pts");
    expect(pts(-0.004)).toBe("0.00 pts");
    expect(pts(0.5)).toBe("+0.50 pts");
  });
});

describe("task #542 item 58 (line 73): every plans link goes to /plans", () => {
  it("no page links to the /pricing redirect", () => {
    for (const f of ["./stock/StockPage.tsx", "./components/Assistant.tsx", "./discovery/CompanyTable.tsx", "./components/rotation/pack/Rotation332.tsx"]) {
      expect(src(f), f).not.toContain('to="/pricing"');
    }
    expect(src("./stock/StockPage.tsx")).toMatch(/<p className="rp-plans" id="plans">[^\n]*<Link to="\/plans">/);
  });
});

describe("task #542 lines 115-134: page wording in sentence case, from the page source", () => {
  it("line 115: the DCF calculator's browser tab and title are both 'DCF valuation calculator'", () => {
    const s = src("./pages/Dcf.tsx");
    expect(s).toContain('useDocTitle("DCF valuation calculator"');
    expect(s).toContain('title="DCF valuation calculator"');
    expect(s).not.toContain('useDocTitle("Fair value calculator"');
  });
  it("line 119: the FII & DII streak reads '2 days selling', not '2 Days Selling'", () => {
    const s = src("./pages/FiiDii.tsx");
    expect(s).toContain('{s.days === 1 ? "day" : "days"}</span>{" "}');
    expect(s).not.toContain('"Day" : "Days"');
    expect(s).not.toContain('"Buying" : "Selling"');
  });
  it("lines 120 and 122: month and column headings show as written, not set in capitals", () => {
    expect(src("./styles/macro.css")).toMatch(/\.mc-heat th \{[^}]*text-transform: none;/);
    expect(src("./superinvestors/Follow.tsx")).toContain("Tracked investors and their latest move</th>");
    expect(src("./styles/superinvestors.css")).toMatch(/table\.si-t thead th \{[^}]*text-transform: none;/);
  });
  it("lines 128-129: Services and Blog titles in sentence case", () => {
    const site = src("./content/site.ts");
    for (const n of ["Wealth planning", "Family financial planning", "Global investing", "Portfolio review & stock selection", "0 → 1 investing"]) expect(site, n).toContain(`name: "${n}"`);
    expect(site).not.toMatch(/name: "(Wealth Planning|Family Financial Planning|Global Investing)"/);
    const blog = src("./pages/Blog594.tsx");   // task #594: the blog home is the handoff's, in Blog594
    expect(blog).toContain(">Long-form articles on investing, finance and markets</h1>");
    expect(blog).not.toContain("Long-Form Articles");
  });
  it("line 124: the Advanced screener's rank column is headed '#' (read as 'Rank'), not 'RANK.'", () => {
    const s = src("./components/screener/ScreenerFrame.tsx");
    expect(s).toContain('<span className="sxp-n" aria-hidden="true">#</span><span className="sr">Rank</span>');
    expect(s).not.toMatch(/>Rank\.<|>RANK\.</);
  });
  it("line 134: the Full table subtitle is 'Grouped by box, strongest rank first.'", () => {
    const s = src("./components/rotation/pack/RotationTable.tsx");
    expect(s).toContain('sub={rw("Grouped by box, strongest rank first.")}');
    expect(s).not.toContain("Click an industry for its summary");
  });
});
