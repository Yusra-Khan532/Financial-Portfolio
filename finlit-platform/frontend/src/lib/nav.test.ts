import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { DASHBOARD, HEADER_ITEMS, HEADER_MENUS, MENU, MF_SCORE, headerHere, isHere, menuMatch } from "./nav";

// Task #553: the header's menus (HEADER_MENUS, header-menus.json) replace the old SECTIONS / MORE / PRICING; every page they list, once each
const all = HEADER_ITEMS;
const menuItems = (id: string) => HEADER_MENUS.find((m) => m.id === id)!.cols.flat().flatMap((g) => g.items);

describe("site map", () => {
  it("task #282: one list of ten groups, each with a heading, a line under it and a folded word, Dashboard on its own above them", () => {
    // task #553: Sectors (Sector Pulse, Sector Rotation) is its own group after Analyse a company
    expect(MENU.map((g) => [g.title, g.short])).toEqual([["My portfolio & watchlists", "Portfolio"], ["Find stocks", "Find"], ["Analyse a company", "Company"], ["Sectors", "Sectors"], ["Compare & chart", "Compare"],
      ["Valuation & SIP calculators", "Calculators"], ["Markets & economy", "Markets"], ["Results, IPO & news", "News"], ["Mutual funds & ETFs", "Mutual funds"], ["Learn", "Learn"], ["Apps & add-ons", "Apps"]]);
    const names = (id: string) => MENU.find((g) => g.id === id)!.items.map((i) => i.label);
    expect(DASHBOARD.to).toBe("/dashboard");
    expect(names("mine")).toEqual(["All my investments", "Equity portfolio", "MF portfolio", "ETF portfolio", "Watchlists", "Alerts"]);   // founder, 25 Nov 2026: My baskets is on the Query builder page
    expect(names("find")).toEqual(["Stock screener", "Advanced stock screener", "Query builder", "Discover", "Superinvestor portfolios"]);   // task #283: the Basic stock screener is retired
    // task #470: Company timeline holds the filings, news and sentiment that moved out of the report; task #709: it moved to Results, IPO & news
    expect(names("company")).toEqual(["Company report", "FinLit Prism", "Profit and revenue forecasting", "Stress Lab", "Annual reports & presentations"]);
    expect(names("compare")).toEqual(["Compare companies", "Chart builder", "Correlation charts"]);
    expect(names("calc")).toEqual(["P/E, EPS & PEG calculator", "DCF valuation calculator", "Reverse valuation", "SIP calculator", "Sharpe ratio calculator", "Sortino ratio calculator"]);   // tasks #439 and #474
    expect(names("sectors")).toEqual(["Sector Pulse", "Sector Rotation", "Sector and industry docs"]);   // task #553: moved from Markets & economy; task #640: the industry docs
    expect(names("markets")).toEqual(["Markets today", "Market events & index", "FII & DII flows", "Block and Bulk Deals", "India economy", "Economy docs", "World markets", "Global Desk sources", "FinLit gauges"]);   // task #317: Commodity prices is off the site; task #553: Markets today first; task #568: Global Desk sources; task #581: FinLit gauges after it; task #588: World markets before them
    expect(names("news")).toEqual(["Results", "Concall monitor", "IPO", "News & filings", "News Journal"]);   // task #752: News sentiments is part of News & filings   // task #709: News sentiments right after News & filings   // task #535: the News Journal after News & filings   // task #278 (after the pack): its line covers results and filings; task #329: one IPOs entry; task #330: one Results entry
    expect(names("funds")).toEqual(["Mutual funds", "Mutual fund screener", "Compare funds", "ETFs", "SIP Pulse"]);   // task #550; task #751 B1: Compare funds
    expect(names("learn")).toEqual(["Sector and economy docs", "Glossary", "Your bookmark", "Insights & blog", "Discussion forums"]);   // task #751 D1: F&O Academy left Learn; the other five keep their order   // founder, 25 Nov 2026: the two sector guides are off the menu
    expect(names("apps")).toEqual(["Browser extension"]);   // 21 Dec 2026 (the owner): Connect AI assistants is for administrators only, off the menu
    // the rules for a heading: four words or fewer, one line under it, no plan names as headings
    for (const g of MENU) { expect(g.title.split(/\s+/).filter((w) => w !== "&").length, g.title).toBeLessThanOrEqual(4); expect(g.line.length, g.line).toBeLessThanOrEqual(59); expect(g.title).not.toMatch(/Gold|Silver|Basic/); }
    // task #553: the header's seven menus; 26 Dec 2026: a group has a title only where its menu holds more than one, and the title is the side menu's word
    expect(HEADER_MENUS.map((s) => s.label)).toEqual(["My portfolio", "Research", "Markets", "Results & news", "MF & ETF", "Plans", "More"]);
    const titles = HEADER_MENUS.flatMap((s) => s.cols.flat().map((g) => g.title).filter(Boolean));
    expect(titles).toEqual(["Find stocks", "Analyse a company", "Sectors", "Compare & chart", "Calculators", "Markets", "Economy", "Learn", "Help and add-ons", "About FinLit"]);
    expect(titles).not.toContain("Gold dashboards");
  });
  it("marks the Gold tools, and every page of the old menu is in the new one", () => {
    expect(MENU.flatMap((g) => g.items).filter((i) => i.gold).map((i) => i.to).sort()).toEqual(["/advanced-score-screener", "/dcf-calculator", "/outlook", "/premium/markets", "/prism", "/reverse-valuation", "/sectors", "/sectors/rotation"]);   // the two sector pages: Gold since 5 Dec 2026 (owner)
    const inMenu = new Set([DASHBOARD.to, ...MENU.flatMap((g) => g.items.map((i) => i.to))]);
    for (const p of ["/dashboard", "/watchlist", "/my-investments", "/holdings", "/mf-portfolio", "/etf-portfolio", "/alerts", "/screener", "/advanced-score-screener", "/query-builder", "/discover", "/superinvestors",
      "/markets", "/research", "/compare", "/prism", "/outlook", "/research/stress-lab", "/eps-calculator", "/dcf-calculator", "/reverse-valuation", "/sip-calculator", "/sharpe-ratio-calculator", "/sortino-ratio-calculator", "/graphs", "/graphs/advanced", "/sectors", "/sectors/rotation", "/fii-dii", "/macro",
      "/results", "/concalls",   // task #330: /results/quarter redirects to /results?view=companies
      "/ipo", "/news", "/funds", "/funds/screener", "/etfs", "/premium/markets", "/glossary", "/browser-extension", "/blog", "/documents", "/forum"]) expect(inMenu.has(p), p).toBe(true);
    expect(inMenu.has("/mcp")).toBe(false);   // 21 Dec 2026: administrators only
  });
  it("founder, 25 Nov 2026: How to use Sector Pulse and How to use Sector Rotation are off the Learn menu and Find a page", () => {
    const learn = MENU.find((g) => g.id === "learn")!.items.map((i) => i.to);
    expect(learn).toEqual(["/learn", "/glossary", "/glossary#your-bookmarks", "/blog", "/forum"]);   // task #751 D1
    const all = [DASHBOARD, ...MENU.flatMap((g) => g.items)].map((i) => i.to);
    expect(all).not.toContain("/learn/sector-signals");
    expect(all).not.toContain("/learn/sector-rotation");
  });
  it("task #317: Commodity prices and Company financials are in no menu and not in Find a page", () => {
    const all = [DASHBOARD, ...MENU.flatMap((g) => g.items)];
    expect(all.map((i) => i.to)).not.toContain("/commodities");
    expect(all.map((i) => i.to)).not.toContain("/premium/fundamentals");
    expect(all.map((i) => i.label)).not.toEqual(expect.arrayContaining(["Commodity prices"]));
    expect(all.map((i) => i.label)).not.toEqual(expect.arrayContaining(["Company financials"]));
  });
  it("Find a page matches the page's name, its line, its group's heading, and the aliases", () => {
    const find = (q: string) => MENU.flatMap((g) => g.items.filter((it) => menuMatch(q, it, g)).map((it) => it.label));
    expect(find("inflation")).toEqual(["India economy", "Economy docs"]);   // task #640: the economy docs name inflation too
    expect(find("crude")).toEqual(expect.arrayContaining(["Stress Lab"]));
    expect(find("annual")).toEqual(["Annual reports & presentations"]);
    expect(find("sip")).toEqual(expect.arrayContaining(["SIP calculator"]));                          // and the rest of "Valuation & SIP calculators", by its heading
    expect(find("documents")).toEqual(["Annual reports & presentations"]);
    expect(find("advanced")).toEqual(expect.arrayContaining(["Advanced stock screener"]));
    expect(find("gold")).toEqual(expect.arrayContaining(["FinLit Prism", "DCF valuation calculator", "Market events & index"]));
    expect(find("valuation")).toEqual(expect.arrayContaining(["P/E, EPS & PEG calculator", "SIP calculator"]));   // the group heading finds all of its pages
    expect(menuMatch("glance", DASHBOARD)).toBe(true);
  });
  it("lists every address once, and every one of them is a real route", () => {
    const paths = all.map((i) => i.to);
    expect(new Set(paths).size).toBe(paths.length);
    expect(paths).toContain("/plans");
    expect(all.some((i) => i.action || i.to.startsWith("#"))).toBe(false);   // Raise a Query and Use the side menu are rows, not pages
    // task #553: Mutual Fund Score is a second way to /funds, in the header's MF & ETF menu only (never in the side menu)
    expect(menuItems("funds").filter((i) => i.to === "/funds").map((i) => i.label)).toEqual(["Mutual funds", "Mutual Fund Score"]);
    expect(MENU.flatMap((g) => g.items)).not.toContain(MF_SCORE);
    const app = readFileSync(new URL("../App.tsx", import.meta.url), "utf8");
    const routes = [...app.matchAll(/path="([^"]+)"/g)].map((m) => "/" + m[1]);
    for (const p of paths.map((x) => x.split("#")[0])) expect(routes.some((r) => r === p || r === p + "/*"), p).toBe(true);   // task #315: "Your bookmark" is /glossary#your-bookmarks (task #748)
  });
  it("task #315: Learn has \"Your bookmark\"; task #748 moved it from the dashboard's Learn card to the glossary", () => {
    const bm = MENU.find((g) => g.id === "learn")!.items.find((it) => it.label === "Your bookmark")!;
    expect(bm.to).toBe("/glossary#your-bookmarks");
    expect(menuItems("more").map((it) => it.label)).toContain("Your bookmark");   // the header's More → Learn too
    expect(isHere("/glossary", bm)).toBe(false);                                      // the Glossary link stays the one marked as here
  });
  it("knows which header menu the visitor is under (task #553: headerHere)", () => {
    expect(headerHere("/screener")?.menu).toBe("research");
    expect(headerHere("/graphs/advanced/valuation")?.menu).toBe("research");
    expect(headerHere("/funds/123")).toEqual({ menu: "funds", to: "/funds" });
    expect(headerHere("/funds")?.menu).not.toBe("research");
    expect(headerHere("/sectors/banks")).toEqual({ menu: "research", to: "/sectors" });
    expect(headerHere("/stocks/RELIANCE")).toEqual({ menu: "research", to: "/research" });
    expect(headerHere("/plans")?.menu).toBe("plans");
    expect(headerHere("/about")?.menu).toBe("more");
    expect(isHere("/results/quarter", all.find((i) => i.to === "/results")!)).toBe(false);   // "end" items match only themselves
    expect(isHere("/graphs/advanced", all.find((i) => i.to === "/graphs")!)).toBe(false);
  });
});

describe("Premium reports tab (task #4)", () => {
  it("is no longer listed under Analyse a company, so no menu, rail or footer shows it", () => {
    expect(HEADER_ITEMS.some((i) => i.to === "/premium/report")).toBe(false);
  });
});
